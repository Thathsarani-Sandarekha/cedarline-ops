"""Idempotent synthetic demo seed. Never contains real customers or listing data."""
from datetime import datetime, timedelta, timezone
from sqlalchemy import select

from app.database import SessionLocal
from app.models import FollowUpTask, Lead, PropertyListing

NAMES = [
    'Ava Brooks', 'Noah Patel', 'Maya Grant', 'Ethan Rivera', 'Olivia Chen', 'Liam Bennett',
    'Sofia Mitchell', 'Lucas Reed', 'Isabella Cruz', 'Henry Walker', 'Amelia Foster',
    'Jack Nguyen', 'Charlotte Hayes', 'James Carter', 'Harper Diaz', 'Benjamin Scott',
    'Ella Morgan', 'Daniel Kim', 'Grace Coleman', 'Samuel Parker', 'Chloe Hughes',
    'Owen Price', 'Nora Bell', 'Leo Anderson',
]
CITIES = ['Dallas', 'Plano', 'Frisco', 'Irving', 'Garland', 'Fort Worth', 'Richardson']


def main():
    with SessionLocal() as db:
        for i, name in enumerate(NAMES, 1):
            email = f'demo.buyer{i:02d}@example.test'
            if db.scalar(select(Lead.id).where(Lead.email == email)):
                continue
            db.add(Lead(full_name=name, email=email, source='synthetic_demo',
                        stage=['new', 'qualified', 'viewing', 'new'][i % 4],
                        consent_to_contact=False))
        for i in range(1, 23):
            reference = f'SYN-DFW-{i:03d}'
            if db.scalar(select(PropertyListing.id).where(PropertyListing.listing_ref == reference)):
                continue
            city = 'Dallas' if i in (21, 22) else CITIES[(i - 1) % len(CITIES)]
            db.add(PropertyListing(listing_ref=reference, street_address=f'{1000 + i} Fictional Cedar Way',
                city=city, state_code='TX', property_type='house' if i % 4 else 'townhome',
                price_usd=(465000 if i == 21 else 498000 if i == 22 else 270000 + (i * 19000) % 425000),
                bedrooms=(3 if i == 21 else 4 if i == 22 else 2 + i % 4), bathrooms=2 + i % 3,
                status='unavailable' if i % 9 == 0 else 'available',
                notes='Synthetic demonstration listing; not an actual property for sale.'))
        db.flush()
        if not db.scalar(select(FollowUpTask.id).limit(1)):
            leads = db.scalars(select(Lead).order_by(Lead.email).limit(6)).all()
            now = datetime.now(timezone.utc)
            for i, lead in enumerate(leads):
                db.add(FollowUpTask(lead_id=lead.id, title=f'Manual check-in with {lead.full_name}',
                                    assigned_to='broker', status='pending', due_at=now + timedelta(days=i+1)))
        db.commit()
        from app.demo_knowledge import seed_advanced
        seed_advanced(db)
    print('Synthetic seed complete: 24 example leads, 22 fictional listings, 6 manual tasks (idempotent).')


if __name__ == '__main__':
    main()
