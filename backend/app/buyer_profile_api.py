"""Read and update one existing buyer without creating another lead or enquiry."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditEvent, BuyerProfilePreferences, Lead
from app.schemas import BuyerProfileRead, BuyerProfileUpdate

router = APIRouter(prefix='/api/v1/leads', tags=['buyer-profile'])


def _profile(lead: Lead, criteria: BuyerProfilePreferences | None) -> BuyerProfileRead:
    record = BuyerProfileRead.model_validate(lead)
    if criteria is None:
        return record
    return record.model_copy(update={
        'preferred_city': criteria.preferred_city,
        'max_price_usd': criteria.max_price_usd,
        'min_bedrooms': criteria.min_bedrooms,
    })


@router.get('/{lead_id}/profile', response_model=BuyerProfileRead)
def read_buyer_profile(lead_id: uuid.UUID, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail='Buyer not found')
    criteria = db.get(BuyerProfilePreferences, lead_id)
    return _profile(lead, criteria)


@router.put('/{lead_id}/profile', response_model=BuyerProfileRead)
def update_buyer_profile(lead_id: uuid.UUID, request: BuyerProfileUpdate,
                         db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail='Buyer not found')

    old = {
        'full_name': lead.full_name, 'email': lead.email, 'phone': lead.phone,
        'consent_to_contact': lead.consent_to_contact,
    }
    lead.full_name = request.full_name.strip()
    lead.email = request.email
    lead.phone = request.phone
    lead.consent_to_contact = request.consent_to_contact

    criteria = db.get(BuyerProfilePreferences, lead_id)
    if criteria is None:
        criteria = BuyerProfilePreferences(lead_id=lead_id)
        db.add(criteria)
    previous_criteria = {
        'preferred_city': criteria.preferred_city,
        'max_price_usd': criteria.max_price_usd,
        'min_bedrooms': criteria.min_bedrooms,
    }
    criteria.preferred_city = request.preferred_city
    criteria.max_price_usd = request.max_price_usd
    criteria.min_bedrooms = request.min_bedrooms

    changed = [key for key, original in {**old, **previous_criteria}.items()
               if original != getattr(lead if key in old else criteria, key)]
    if changed:
        # Do not copy phone numbers or other personal details into audit logs.
        db.add(AuditEvent(actor='broker', action='buyer.profile_updated',
                          entity_id=str(lead.id), details={'changed_fields': changed}))
    db.commit()
    db.refresh(lead)
    return _profile(lead, criteria)
