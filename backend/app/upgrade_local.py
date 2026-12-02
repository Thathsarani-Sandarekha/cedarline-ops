"""Non-destructive schema upgrade for local SQLite demos created with create_all.

Creates missing tables and the broker-slot partial uniqueness guard. Existing
leads, workflows, appointments, and messages are never dropped.
"""
from sqlalchemy import text
from app.database import Base, engine
from app import models  # noqa: F401

def upgrade():
    Base.metadata.create_all(bind=engine)
    if engine.dialect.name in ('sqlite','postgresql'):
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_confirmed_broker_slot "
                "ON appointments (start_at) WHERE status = 'confirmed'"))
    print('Local schema checked. Missing tables/indexes created without clearing records.')

if __name__=='__main__':
    upgrade()
