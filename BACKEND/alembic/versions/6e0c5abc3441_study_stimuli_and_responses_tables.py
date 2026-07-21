"""study_stimuli and study_responses tables (v2 W4)

Revision ID: 6e0c5abc3441
Revises: cc5f31353093
Create Date: 2026-07-21 03:15:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6e0c5abc3441'
down_revision = 'cc5f31353093'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'study_stimuli',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('alert_id', sa.String(length=36), nullable=False),
        sa.Column('attribution_json', sa.JSON(), nullable=False),
        sa.Column('narrative', sa.Text(), nullable=False),
        sa.Column('claimed_features_json', sa.JSON(), nullable=False),
        sa.Column('efm', sa.Float(), nullable=False),
        sa.Column('ana', sa.Float(), nullable=False),
        sa.Column('pc', sa.Float(), nullable=False),
        sa.Column('hallucination_rate', sa.Float(), nullable=False),
        sa.Column('planted_low_faithfulness', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['alert_id'], ['alerts.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'study_responses',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('stimulus_id', sa.String(length=36), nullable=False),
        sa.Column('participant_hash', sa.String(length=64), nullable=False),
        sa.Column('faithfulness_rating', sa.Integer(), nullable=False),
        sa.Column('trust_rating', sa.Integer(), nullable=False),
        sa.Column('ts', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['stimulus_id'], ['study_stimuli.id']),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('study_responses')
    op.drop_table('study_stimuli')
