"""model_versions.dataset column (v2 W6)

Revision ID: cbce303a72ef
Revises: 89399864845a
Create Date: 2026-07-21 05:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'cbce303a72ef'
down_revision = '89399864845a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('model_versions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('dataset', sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('model_versions', schema=None) as batch_op:
        batch_op.drop_column('dataset')
