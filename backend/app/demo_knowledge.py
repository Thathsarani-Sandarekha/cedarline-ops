"""Idempotent, labeled fictional business knowledge and six months of simulated data."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import BusinessKnowledge, SyntheticMarketPoint
from app.seed import CITIES

KNOWLEDGE = [
 ('brand-voice', 'brand', 'Brand voice', 'Cedarline is a fictional Dallas-area brokerage. Be professional, concise, clear and welcoming. Never promise financing, returns, guaranteed availability or sale outcomes. Use verified listing facts only.'),
 ('marketing-compliance', 'policy', 'Marketing approval and compliance', 'All properties and customers are synthetic. Include SYNTHETIC PORTFOLIO LISTING / NOT FOR PUBLICATION. Broker approval is required before any external communication. Do not send email, SMS, or publish automatically.'),
 ('buyer-intake', 'process', 'Buyer qualification process', 'Ask for city, maximum budget, minimum bedrooms and viewing preferences. Record missing answers. Do not assume financing eligibility. Follow-ups are drafted, not delivered.'),
 ('seller-intake', 'process', 'Seller intake process', 'Gather property reference and an authorized broker review request. Synthetic asking prices are examples only, not appraisals. Comparable listings are asking prices, not actual closed sales.'),
 ('campaign-guidelines', 'brand', 'Social and campaign guidelines', 'Provide a factual content calendar idea, two social post variants, a 20-second video script and a draft email; all are review-only sandbox artifacts. Avoid claims not present in the verified property record.'),
]


def seed_advanced(db: Session):
    for slug, category, title, content in KNOWLEDGE:
        if db.scalar(select(BusinessKnowledge.id).where(BusinessKnowledge.slug == slug)) is None:
            db.add(BusinessKnowledge(slug=slug, category=category, title=title, content=content))
    # Explicitly synthetic, deterministic price trend. Not a real Dallas MLS feed.
    for city_index, city in enumerate(CITIES):
        base = 325000 + city_index * 24000
        for month_index, month in enumerate(('2026-06','2026-07','2026-08','2026-09','2026-10','2026-11')):
            if db.scalar(select(SyntheticMarketPoint.id).where(SyntheticMarketPoint.city == city,
                                                               SyntheticMarketPoint.month == month)) is None:
                db.add(SyntheticMarketPoint(city=city, month=month,
                    simulated_median_usd=base + (month_index - 2) * 3500 + (city_index % 3) * 900,
                    simulated_transactions=18 + city_index * 2 + (month_index % 4)))
    db.commit()
