"""Phase 3 memory and personalization

Revision ID: 8c3f2a1d9b70
Revises: 5bfc1803f6ec
"""
from alembic import op
import sqlalchemy as sa
revision = '8c3f2a1d9b70'
down_revision = '5bfc1803f6ec'
branch_labels = None
depends_on = None
def upgrade():
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('memory_enabled', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column('custom_instructions', sa.Text(), nullable=False, server_default=''))
        batch.add_column(sa.Column('response_style', sa.String(length=30), nullable=False, server_default='balanced'))
        batch.add_column(sa.Column('preferred_language', sa.String(length=60), nullable=False, server_default='Auto'))
    op.create_table('memories', sa.Column('id', sa.Integer(), primary_key=True), sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('content', sa.String(length=500), nullable=False), sa.Column('category', sa.String(length=40), nullable=False, server_default='general'), sa.Column('source', sa.String(length=20), nullable=False, server_default='manual'), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_memories_user_id', 'memories', ['user_id'])
def downgrade():
    op.drop_index('ix_memories_user_id', table_name='memories'); op.drop_table('memories')
    with op.batch_alter_table('users') as batch:
        batch.drop_column('preferred_language'); batch.drop_column('response_style'); batch.drop_column('custom_instructions'); batch.drop_column('memory_enabled')
