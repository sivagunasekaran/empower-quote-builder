
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.services.rate_card.rate_card_retrieval_service import (
    get_rate_card,
    RateCardNotFoundError,
    RateCardConfigurationError,
    InvalidRateCardRequestError,
)


class BillingCalculationError(Exception):
    pass


def calculate_quote_line_billing(
    db: Session,
    *,
    business_section_id: int,
    role_id: int,
    geo_location_id: int,
    tier_id: int,
    year: int,
    effort_hours: Decimal,
) -> tuple[Decimal, Decimal]:

    if effort_hours is None:
        raise BillingCalculationError(
            "Effort hours are required."
        )

    effort = Decimal(str(effort_hours))

    if not effort.is_finite() or effort < 0:
        raise BillingCalculationError(
            "Effort hours must be valid and non-negative."
        )

    try:
        rate_card = get_rate_card(
            db,
            business_section_id=business_section_id,
            role_id=role_id,
            geo_location_id=geo_location_id,
            tier_id=tier_id,
            year=year,
        )

    except (
        RateCardNotFoundError,
        RateCardConfigurationError,
        InvalidRateCardRequestError,
    ) as exc:
        raise BillingCalculationError(str(exc)) from exc

    if rate_card.bill_rate is None:
        raise BillingCalculationError(
            "Bill rate is missing from the rate card."
        )

    bill_rate = Decimal(str(rate_card.bill_rate))

    if not bill_rate.is_finite() or bill_rate <= 0:
        raise BillingCalculationError(
            "Rate card contains an invalid bill rate."
        )

    billing_amount = (
        effort * bill_rate
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    return bill_rate, billing_amount
