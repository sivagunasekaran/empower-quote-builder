
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    BigInteger,
    Numeric,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class RateCard(Base):
    __tablename__ = "rate_cards"

    __table_args__ = (
        UniqueConstraint(
            "business_section_id",
            "role_id",
            "geo_location_id",
            "tier_key",
            "year",
            name="uq_rate_card_business_role_geo_tier_year",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    business_section_id: Mapped[int] = mapped_column(
        ForeignKey("business_sections.id"),
        nullable=False,
        index=True,
    )

    role_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("roles.id"),
        nullable=False,
        index=True,
    )

    geo_location_id: Mapped[int] = mapped_column(
    BigInteger,
    ForeignKey("geo_locations.id"),
    nullable=False,
    index=True,
    )

    tier_id: Mapped[int | None] = mapped_column(
    BigInteger,
    ForeignKey("tiers.id"),
    nullable=True,
    )

    # Internal uniqueness key:
    # "TIER:1" for a tier, "NA" when tier is not applicable.
    tier_key: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="NA",
    )

    year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bill_rate: Mapped[Decimal] = mapped_column(
        Numeric(12, 4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
    )

    escalation_percentage: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2),
        nullable=True,
    )

    source_sheet: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="Global Rate Card Dummy",
    )

    source_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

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

    
