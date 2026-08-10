"""add OTP challenge purpose

Revision ID: f92a61d7c3e8
Revises: e81c72a5b4f0
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f92a61d7c3e8"
down_revision: Union[str, Sequence[str], None] = "e81c72a5b4f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "otp_challenges",
        sa.Column(
            "purpose",
            sa.Enum("registration", "password_reset", name="otppurpose"),
            nullable=False,
            server_default="registration",
        ),
    )


def downgrade() -> None:
    op.drop_column("otp_challenges", "purpose")
