
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import (
    BigInteger,
    String,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
    Integer,
    Numeric,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class QuoteLine(Base):
    __tablename__ = "quote_lines"

    __table_args__ = (
    UniqueConstraint(
        "quote_id",
        "line_number",
        name="uq_quote_lines_quote_id_line_number",
    ),
    UniqueConstraint(
        "quote_id",
        "employee_id",
        name="uq_quote_lines_quote_employee",
    ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    quote_id: Mapped[int] = mapped_column(
        ForeignKey("quotes.id"),
        nullable=False,
        index=True,
    )

    line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Position identity
    position_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="NEW",
    )

    position_acc_id: Mapped[str | None] = mapped_column(
        String(30),
        ForeignKey("position_registry.position_acc_id"),
        nullable=True,
        index=True,
    )

    resource_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    # Employee assignment
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id"),
        nullable=True,
        index=True,
    )

    # Position role
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id"),
        nullable=False,
        index=True,
    )

    # Tier and geography
    tier_id: Mapped[int | None] = mapped_column(
        ForeignKey("tiers.id"),
        nullable=True,
        index=True,
    )

    geo_location_id: Mapped[int | None] = mapped_column(
        ForeignKey("geo_locations.id"),
        nullable=True,
        index=True,
    )

    # Individual position dates
    start_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    # Position-specific information
    cost_centre: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    cost_centre_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    delivery_lead: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    project_manager: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="UNSTAFFED",
        nullable=False,
    )

    # Audit timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Business section
    business_section_id: Mapped[int | None] = mapped_column(
        ForeignKey("business_sections.id"),
        nullable=True,
        index=True,
    )

        # Effort calculation snapshot
    effort_hours: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    calculated_effort_hours: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

        # Effort calculation snapshot
    effort_hours: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    monthly_working_hours: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )

    effort_convention: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # Rate and billing snapshot
    bill_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4),
        nullable=True,
    )

    calculated_bill_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4),
        nullable=True,
    )

    billing_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )