"""add subscription billing_cycle

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-08-30 00:00:00.000000

Adds `subscriptions.billing_cycle` (monthly/yearly) so the annual pricing
option (Plus 490k/năm, Pro 990k/năm -- 2 months free vs paying monthly) is
tracked per user, not just displayed on the pricing page. Backfills every
existing row to `monthly` (the only cycle that existed before this).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Unlike op.create_table, ADD COLUMN does not auto-create a new Postgres enum
    # type on first use -- it has to already exist (same pattern as
    # d4e8a2c6f091_add_bank_accounts_and_sepay_fields.py).
    billing_cycle_type = sa.Enum("monthly", "yearly", name="billingcycle")
    billing_cycle_type.create(op.get_bind(), checkfirst=True)

    op.add_column(
        "subscriptions",
        sa.Column("billing_cycle", billing_cycle_type, nullable=False, server_default="monthly"),
    )


def downgrade() -> None:
    op.drop_column("subscriptions", "billing_cycle")
    sa.Enum(name="billingcycle").drop(op.get_bind(), checkfirst=True)
