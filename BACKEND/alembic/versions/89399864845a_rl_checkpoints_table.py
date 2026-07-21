"""rl_checkpoints table (v2 W5)

Revision ID: 89399864845a
Revises: 6e0c5abc3441
Create Date: 2026-07-21 04:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '89399864845a'
down_revision = '6e0c5abc3441'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'rl_checkpoints',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('version', sa.String(length=50), nullable=False),
        sa.Column('path', sa.String(length=500), nullable=False),
        sa.Column('reward_config_json', sa.JSON(), nullable=False),
        sa.Column('metrics_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('rl_checkpoints')
