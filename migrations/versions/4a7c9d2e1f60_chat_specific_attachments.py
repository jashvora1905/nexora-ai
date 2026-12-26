"""Add conversation-scoped chat attachments.

Revision ID: 4a7c9d2e1f60
Revises: 2d4a6f8c1e30
"""
from alembic import op
import sqlalchemy as sa

revision = '4a7c9d2e1f60'
down_revision = '2d4a6f8c1e30'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('messages') as batch:
        batch.add_column(sa.Column('attachments_json', sa.Text(), nullable=True))
    op.create_table(
        'chat_attachments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('conversation_id', sa.Integer(), sa.ForeignKey('conversations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('stored_name', sa.String(length=80), nullable=False, unique=True),
        sa.Column('file_type', sa.String(length=20), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('extracted_text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_chat_attachments_conversation_id', 'chat_attachments', ['conversation_id'])
    op.create_index('ix_chat_attachments_user_id', 'chat_attachments', ['user_id'])


def downgrade():
    op.drop_index('ix_chat_attachments_user_id', table_name='chat_attachments')
    op.drop_index('ix_chat_attachments_conversation_id', table_name='chat_attachments')
    op.drop_table('chat_attachments')
    with op.batch_alter_table('messages') as batch:
        batch.drop_column('attachments_json')
