"""narrative attack_suspected column (v2 W1)

Revision ID: 65389cc32238
Revises: b6941a9aff9a
Create Date: 2026-07-21 01:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '65389cc32238'
down_revision = 'b6941a9aff9a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('narratives', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('attack_suspected', sa.Boolean(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table('narratives', schema=None) as batch_op:
        batch_op.drop_column('attack_suspected')
