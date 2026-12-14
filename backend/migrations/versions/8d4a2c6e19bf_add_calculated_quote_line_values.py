"""Preserve calculated hours and rates alongside editable values."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8d4a2c6e19bf"
down_revision: Union[str, Sequence[str], None] = "36c4d870aa9a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "quote_lines",
        sa.Column("calculated_effort_hours", sa.Numeric(10, 2), nullable=True),
    )
    op.add_column(
        "quote_lines",
        sa.Column("calculated_bill_rate", sa.Numeric(12, 4), nullable=True),
    )
    op.execute(
        "UPDATE quote_lines SET calculated_effort_hours = effort_hours"
    )
    op.execute("UPDATE quote_lines SET calculated_bill_rate = bill_rate")


def downgrade() -> None:
    op.drop_column("quote_lines", "calculated_bill_rate")
    op.drop_column("quote_lines", "calculated_effort_hours")
