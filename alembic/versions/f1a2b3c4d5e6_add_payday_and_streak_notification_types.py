"""add payday_spending_spike and small_purchase_streak notification types

Revision ID: f1a2b3c4d5e6
Revises: d93a21cab551
Create Date: 2026-08-13 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f1a2b3c4d5e6'
down_revision: Union[str, Sequence[str], None] = 'd93a21cab551'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_OLD_TYPES = ('budget_warning', 'budget_exceeded', 'goal_milestone', 'goal_completed', 'spending_pattern_alert')
_NEW_TYPES = (*_OLD_TYPES, 'payday_spending_spike', 'small_purchase_streak')


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('notifications') as batch_op:
        batch_op.alter_column(
            'type',
            existing_type=sa.Enum(*_OLD_TYPES, name='notificationtype'),
            type_=sa.Enum(*_NEW_TYPES, name='notificationtype'),
            existing_nullable=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('notifications') as batch_op:
        batch_op.alter_column(
            'type',
            existing_type=sa.Enum(*_NEW_TYPES, name='notificationtype'),
            type_=sa.Enum(*_OLD_TYPES, name='notificationtype'),
            existing_nullable=False,
        )
