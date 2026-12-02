"""Demo workflow state, bookings, and sandbox outbox.
Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('workflow_runs', sa.Column('state_json', sa.JSON(), nullable=True))
    op.create_table('appointments',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('workflow_id', sa.Uuid(), sa.ForeignKey('workflow_runs.id'), nullable=False, unique=True),
        sa.Column('property_listing_id', sa.Uuid(), sa.ForeignKey('property_listings.id'), nullable=False),
        sa.Column('start_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(30), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('property_listing_id', 'start_at', name='uq_property_appointment_slot'))
    op.create_table('sandbox_outbox',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('workflow_id', sa.Uuid(), sa.ForeignKey('workflow_runs.id'), nullable=False, unique=True),
        sa.Column('recipient', sa.String(255), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('status', sa.String(30), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))

def downgrade():
    op.drop_table('sandbox_outbox')
    op.drop_table('appointments')
    op.drop_column('workflow_runs', 'state_json')
