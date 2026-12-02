"""Grounded portfolio reports using VERIFIED SYNTHETIC listings and synthetic market series."""
from datetime import datetime, timezone
from statistics import median
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agent_permissions import require_tool
from app.models import AuditEvent, MarketReport, PropertyListing, SyntheticMarketPoint


def report_to_dict(record: MarketReport) -> dict:
    return {'id': str(record.id), 'audience': record.audience, 'report': record.report_json,
            'created_at': record.created_at.isoformat() if record.created_at else None}


def build_report(db: Session, listing_ref: str, audience: str = 'buyer', persist: bool = True) -> dict:
    require_tool('Property Research', 'listing_read')
    require_tool('Property Research', 'market_read')
    if audience not in ('buyer', 'seller'):
        raise HTTPException(422, 'Audience must be buyer or seller')
    subject = db.scalar(select(PropertyListing).where(PropertyListing.listing_ref == listing_ref))
    if subject is None or subject.status != 'available':
        raise HTTPException(404, 'Verified available listing not found')
    # Same city, type and within one bedroom. Deliberately exclude the subject.
    comps = db.scalars(select(PropertyListing).where(
        PropertyListing.city == subject.city,
        PropertyListing.property_type == subject.property_type,
        PropertyListing.status == 'available',
        PropertyListing.id != subject.id,
        PropertyListing.bedrooms >= max(0, subject.bedrooms - 1),
        PropertyListing.bedrooms <= subject.bedrooms + 1,
    ).order_by(PropertyListing.listing_ref).limit(12)).all()
    prices = [p.price_usd for p in comps]
    points = db.scalars(select(SyntheticMarketPoint).where(
        SyntheticMarketPoint.city == subject.city).order_by(SyntheticMarketPoint.month)).all()
    series = [{'month': p.month, 'simulated_median_usd': p.simulated_median_usd,
               'simulated_transactions': p.simulated_transactions} for p in points]
    change_pct = (round((points[-1].simulated_median_usd / points[0].simulated_median_usd - 1) * 100, 2)
                  if len(points) >= 2 and points[0].simulated_median_usd else None)
    comp_median = int(median(prices)) if prices else None
    gap_pct = round((subject.price_usd / comp_median - 1) * 100, 1) if comp_median else None
    assessment = ('Below local synthetic comparable asking-price median' if gap_pct is not None and gap_pct < 0 else
                  'Above local synthetic comparable asking-price median' if gap_pct is not None and gap_pct > 0 else
                  'At local synthetic comparable asking-price median' if gap_pct is not None else
                  'Insufficient comparable listings for an asking-price comparison')
    narrative = (f'Buyer: the subject asking price is {assessment.lower()}; examine condition, location and financing before proceeding.'
                 if audience == 'buyer' else
                 f'Seller: {assessment.lower()}; ask a licensed professional to review pricing and property condition.')
    result = {
        'listing_ref': subject.listing_ref, 'city': subject.city, 'audience': audience,
        'subject': {'listing_ref': subject.listing_ref, 'asking_price_usd': subject.price_usd,
                    'bedrooms': subject.bedrooms, 'bathrooms': subject.bathrooms,
                    'property_type': subject.property_type, 'street_address': subject.street_address},
        'comparable_count': len(comps),
        'comparables': [{'listing_ref': p.listing_ref, 'asking_price_usd': p.price_usd,
                         'bedrooms': p.bedrooms, 'property_type': p.property_type} for p in comps],
        'comparable_median_asking_usd': comp_median, 'subject_vs_comp_median_pct': gap_pct,
        'synthetic_monthly_market_series': series, 'synthetic_series_change_pct': change_pct,
        'assessment': assessment, 'recommendation': narrative,
        'source_type': 'synthetic_portfolio_data',
        'limitations': ['Fictional properties and simulated monthly observations',
                        'Asking prices, not closed-sale comparables or verified market statistics',
                        'Not an appraisal, investment recommendation, or actual market forecast'],
    }
    if persist:
        require_tool('Property Research', 'report_write')
        saved = MarketReport(listing_id=subject.id, audience=audience, report_json=result)
        db.add(saved)
        db.flush()
        db.add(AuditEvent(actor='Property Research', action='research.report_generated',
            entity_id=str(saved.id), details={'listing_ref': listing_ref, 'audience': audience,
                                              'comparable_count': len(comps), 'synthetic': True}))
        db.commit()
        result['report_id'] = str(saved.id)
    return result
