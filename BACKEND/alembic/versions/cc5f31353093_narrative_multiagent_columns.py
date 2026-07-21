"""narrative explainer_mode + agent_trace_json columns (v2 W2)

Revision ID: cc5f31353093
Revises: 65389cc32238
Create Date: 2026-07-21 02:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'cc5f31353093'
down_revision = '65389cc32238'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('narratives', schema=None) as batch_op:
        batch_op.add_column(sa.Column('explainer_mode', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('agent_trace_json', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('narratives', schema=None) as batch_op:
        batch_op.drop_column('agent_trace_json')
        batch_op.drop_column('explainer_mode')
