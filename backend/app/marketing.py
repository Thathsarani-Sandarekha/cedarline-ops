"""Marketing specialist: model chooses only a constrained angle, facts come from SQL."""
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import AuditEvent, MarketingDraft, PropertyListing, BusinessKnowledge
from app.reasoning import groq_choose_marketing_angle, ReasoningError
from app.schemas import MarketingCreate
from app.agent_permissions import require_tool


def as_dict(draft: MarketingDraft) -> dict:
    return {'id': str(draft.id), 'listing_ref': draft.evidence_json['listing_ref'],
            'channel': draft.channel, 'angle': draft.angle, 'headline': draft.headline,
            'body': draft.body, 'status': draft.status, 'decision_mode': draft.decision_mode,
            'model_calls': draft.model_calls, 'evidence': draft.evidence_json,
            'created_at': draft.created_at.isoformat() if draft.created_at else None}


def create_draft(db: Session, req: MarketingCreate, commit: bool = True) -> dict:
    require_tool('Marketing Agent', 'draft_write')
    require_tool('Marketing Agent', 'listing_read')
    require_tool('Marketing Agent', 'brand_read')
    listing = db.scalar(select(PropertyListing).where(PropertyListing.listing_ref == req.listing_ref))
    if listing is None or listing.status != 'available':
        raise HTTPException(409, 'Listing unavailable; cannot create a marketing draft')
    facts = {'listing_ref': listing.listing_ref, 'street_address': listing.street_address,
             'city': listing.city, 'state_code': listing.state_code,
             'price_usd': listing.price_usd, 'bedrooms': listing.bedrooms,
             'bathrooms': listing.bathrooms, 'property_type': listing.property_type,
             'synthetic': True}
    mode = get_settings().reasoning_mode
    if mode not in ('scripted', 'groq'):
        raise HTTPException(400, 'Unsupported reasoning mode')
    brand = db.scalar(select(BusinessKnowledge).where(BusinessKnowledge.slug == 'brand-voice'))
    try:
        angle = groq_choose_marketing_angle(facts, req.channel, brand.content if brand else '') if mode == 'groq' else 'space'
    except ReasoningError as exc:
        raise HTTPException(502, str(exc)) from exc
    # Safe renderer: business-specific knowledge controls tone; SQL controls facts.
    compliance = db.scalar(select(BusinessKnowledge).where(BusinessKnowledge.slug == 'marketing-compliance'))
    phrase = {
        'location': f'A {listing.property_type} in {listing.city}, {listing.state_code}',
        'space': f'{listing.bedrooms}-bedroom {listing.property_type} in {listing.city}',
        'value': f'{listing.city} home listed at ${listing.price_usd:,}',
    }[angle]
    facts_line = (f'{listing.street_address}, {listing.city}, {listing.state_code}. '
                  f'{listing.bedrooms} bedrooms, {listing.bathrooms} bathrooms. '
                  f'Asking price ${listing.price_usd:,}. Ref {listing.listing_ref}.')
    disclaimer = '[SYNTHETIC PORTFOLIO LISTING — NOT FOR PUBLICATION]'
    headline = phrase
    if req.channel == 'video_script':
        headline = '20-second property video script — ' + listing.listing_ref
        body = ('[0–5s: Exterior photo of synthetic listing] ' + phrase + '. '
                '[5–14s: Show verified listing details] ' + facts_line + ' '
                '[14–20s: Call to action] Contact the brokerage for a viewing enquiry. ' + disclaimer)
    elif req.channel == 'campaign':
        headline = '7-day campaign plan — ' + listing.listing_ref
        body = ('Day 1: Introduce verified listing: ' + facts_line + '\n'
                'Day 3: Social caption: Explore ' + phrase + '. Contact us for details.\n'
                'Day 5: Short video script: Show the exterior; say ' + facts_line + '\n'
                'Day 7: Draft follow-up email (requires consent and approval): '
                'Would you like information about ' + listing.listing_ref + '?\n' + disclaimer)
    elif req.channel == 'email':
        body = ('Subject: Property details for ' + listing.listing_ref + '\n'
                'Hello, here are the verified synthetic listing details: ' + facts_line + ' '
                'Reply if you would like a proposed viewing time. Manual approval and consent required. ' + disclaimer)
    elif req.channel == 'listing':
        body = phrase + '. ' + facts_line + ' Contact the brokerage for viewing details. ' + disclaimer
    else:
        lead_in = 'Explore ' if brand and ('friendly' in brand.content.lower() or 'welcoming' in brand.content.lower()) else 'Property details: '
        body = lead_in + phrase + '. ' + facts_line + ' Contact the brokerage to ask about a viewing. ' + disclaimer
    facts['brand_knowledge_version'] = brand.version if brand else None
    facts['brand_guidance_applied'] = bool(brand)
    facts['approval_required_by_company_policy'] = bool(compliance)
    facts['tone'] = 'friendly' if brand and ('friendly' in brand.content.lower() or 'welcoming' in brand.content.lower()) else 'professional'
    facts['compliance_knowledge_version'] = compliance.version if compliance else None
    facts['copy_source'] = 'verified_listing_and_local_brand_policy'
    draft = MarketingDraft(listing_id=listing.id, channel=req.channel, angle=angle,
                           headline=headline, body=body, evidence_json=facts,
                           decision_mode=mode, model_calls=int(mode == 'groq'))
    db.add(draft)
    db.flush()
    db.add(AuditEvent(actor='Marketing Agent', action='marketing.draft_created', entity_id=str(draft.id),
                      details={'listing_ref': listing.listing_ref, 'mode': mode,
                               'tool': 'verified_listing_lookup', 'approval_required': True}))
    if commit:
        db.commit()
        db.refresh(draft)
    return as_dict(draft)


def review_draft(db: Session, draft_id, action: str) -> dict:
    draft = db.get(MarketingDraft, draft_id)
    if draft is None:
        raise HTTPException(404, 'Marketing draft not found')
    target = 'approved_sandbox' if action == 'approve' else 'rejected'
    if draft.status == target:
        return as_dict(draft)  # idempotent same-decision retry
    if draft.status != 'pending_approval':
        raise HTTPException(409, 'Already reviewed; cannot change decision')
    listing = db.get(PropertyListing, draft.listing_id)
    if action == 'approve' and (not listing or listing.status != 'available'):
        raise HTTPException(409, 'Listing no longer available')
    draft.status = target
    draft.reviewed_at = datetime.now(timezone.utc)
    db.add(AuditEvent(actor='broker', action='marketing.' + target,
                      entity_id=str(draft.id), details={'delivery': 'sandbox_only'}))
    db.commit()
    return as_dict(draft)
