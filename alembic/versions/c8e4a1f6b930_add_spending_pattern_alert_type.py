"""add spending_pattern_alert notification type

Revision ID: c8e4a1f6b930
Revises: f32c5dbda57a
Create Date: 2026-08-11 09:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8e4a1f6b930'
down_revision: Union[str, Sequence[str], None] = 'f32c5dbda57a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_OLD_TYPES = ('budget_warning', 'budget_exceeded', 'goal_milestone', 'goal_completed')
_NEW_TYPES = (*_OLD_TYPES, 'spending_pattern_alert')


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
