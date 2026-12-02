
from sqlalchemy.orm import Session

from app.models.rate_card.rate_card import RateCard


class RateCardNotFoundError(Exception):
    pass


class RateCardConfigurationError(Exception):
    pass


class InvalidRateCardRequestError(Exception):
    pass


def get_rate_card(
    db: Session,
    *,
    business_section_id: int | None = None,
    role_id: int,
    geo_location_id: int,
    tier_id: int,
    year: int,
) -> RateCard:
    """
    Find one rate card by role, geography, tier, year, and optionally
    business section for callers that require section-specific pricing.
    """

    if role_id <= 0:
        raise InvalidRateCardRequestError(
            "Role ID must be positive."
        )

    if business_section_id is not None and business_section_id <= 0:
        raise InvalidRateCardRequestError(
            "Business section ID must be positive."
        )

    if geo_location_id <= 0:
        raise InvalidRateCardRequestError(
            "Geography ID must be positive."
        )

    if tier_id is None:
        raise InvalidRateCardRequestError(
            "Tier ID is required."
        )
    
    if tier_id <= 0:
        raise InvalidRateCardRequestError(
            "Tier ID must be positive."
        )

    if year < 2000 or year > 2100:
        raise InvalidRateCardRequestError(
            "Rate-card year must be between 2000 and 2100."
        )

    query = db.query(RateCard).filter(
        RateCard.role_id == role_id,
        RateCard.geo_location_id == geo_location_id,
        RateCard.tier_id == tier_id,
        RateCard.year == year,
    )
    if business_section_id is not None:
        query = query.filter(
            RateCard.business_section_id == business_section_id
        )

    matches = query.limit(2).all()

    if not matches:
        raise RateCardNotFoundError(
            "No rate card found for role "
            f"{role_id}, geography {geo_location_id}, "
            f"tier {tier_id}, and year {year}."
        )

    if len(matches) > 1:
        raise RateCardConfigurationError(
            "Multiple rate cards match role, geography, "
            "tier, and year. Check duplicate rate-card records."
        )

    return matches[0]
