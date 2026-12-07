"""Durable conversation context and idempotent turn results; additive only."""
from alembic import op
import sqlalchemy as sa
revision = '20261207_0002'
down_revision = '20261130_0001'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('incidents', sa.Column('conversation_context', sa.JSON(), nullable=False, server_default=sa.text("'{}'")))
    op.add_column('messages', sa.Column('turn_result', sa.JSON(), nullable=True))

def downgrade():
    op.drop_column('messages', 'turn_result')
    op.drop_column('incidents', 'conversation_context')
