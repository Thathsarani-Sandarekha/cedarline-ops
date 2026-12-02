"""Marketing draft approvals. Revision ID: 0003, Revises: 0002"""
from alembic import op
import sqlalchemy as sa
revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('marketing_drafts',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('listing_id', sa.Uuid(), sa.ForeignKey('property_listings.id'), nullable=False),
        sa.Column('channel', sa.String(30), nullable=False),
        sa.Column('angle', sa.String(30), nullable=False),
        sa.Column('headline', sa.String(180), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('status', sa.String(25), nullable=False),
        sa.Column('decision_mode', sa.String(20), nullable=False),
        sa.Column('model_calls', sa.Integer(), nullable=False),
        sa.Column('evidence_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('reviewed_at', sa.DateTime(timezone=True)))
    op.create_index('ix_marketing_drafts_listing_id', 'marketing_drafts', ['listing_id'])
    op.create_index('uq_confirmed_broker_slot', 'appointments', ['start_at'], unique=True,
                    sqlite_where=sa.text("status = 'confirmed'"),
                    postgresql_where=sa.text("status = 'confirmed'"))

def downgrade():
    op.drop_index('uq_confirmed_broker_slot', 'appointments')
    op.drop_index('ix_marketing_drafts_listing_id', 'marketing_drafts')
    op.drop_table('marketing_drafts')
