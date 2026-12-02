"""Initial business schema.

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('leads',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('full_name', sa.String(120), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('phone', sa.String(40)),
        sa.Column('stage', sa.String(30), server_default='new', nullable=False),
        sa.Column('source', sa.String(50), nullable=False),
        sa.Column('consent_to_contact', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_table('property_listings',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('listing_ref', sa.String(30), nullable=False),
        sa.Column('street_address', sa.String(180), nullable=False),
        sa.Column('city', sa.String(80), nullable=False),
        sa.Column('state_code', sa.String(2), nullable=False),
        sa.Column('property_type', sa.String(40), nullable=False),
        sa.Column('price_usd', sa.Integer(), nullable=False),
        sa.Column('bedrooms', sa.Integer(), nullable=False),
        sa.Column('bathrooms', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(25), nullable=False),
        sa.Column('notes', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('listing_ref'))
    op.create_index('ix_listings_city_price', 'property_listings', ['city', 'price_usd'])
    op.create_table('enquiry_events',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('lead_id', sa.Uuid(), nullable=False),
        sa.Column('source', sa.String(50), nullable=False),
        sa.Column('external_event_id', sa.String(120), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('payload_hash', sa.String(64), nullable=False),
        sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('source', 'external_event_id', name='uq_enquiry_source_external_id'))
    op.create_index('ix_enquiry_events_lead_id', 'enquiry_events', ['lead_id'])
    op.create_table('follow_up_tasks',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('lead_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(180), nullable=False),
        sa.Column('status', sa.String(25), nullable=False),
        sa.Column('assigned_to', sa.String(80), nullable=False),
        sa.Column('due_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_follow_up_tasks_lead_id', 'follow_up_tasks', ['lead_id'])
    op.create_table('workflow_runs',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('lead_id', sa.Uuid(), nullable=False),
        sa.Column('enquiry_event_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['enquiry_event_id'], ['enquiry_events.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('enquiry_event_id'))
    op.create_index('ix_workflow_runs_lead_id', 'workflow_runs', ['lead_id'])
    op.create_table('audit_events',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('actor', sa.String(60), nullable=False),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('entity_id', sa.String(50), nullable=False),
        sa.Column('details', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'))


def downgrade():
    op.drop_table('audit_events')
    op.drop_index('ix_workflow_runs_lead_id', 'workflow_runs')
    op.drop_table('workflow_runs')
    op.drop_index('ix_follow_up_tasks_lead_id', 'follow_up_tasks')
    op.drop_table('follow_up_tasks')
    op.drop_index('ix_enquiry_events_lead_id', 'enquiry_events')
    op.drop_table('enquiry_events')
    op.drop_index('ix_listings_city_price', 'property_listings')
    op.drop_table('property_listings')
    op.drop_table('leads')
