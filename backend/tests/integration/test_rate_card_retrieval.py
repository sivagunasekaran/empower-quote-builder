
import pytest

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.rate_card.rate_card import RateCard
from app.services.rate_card.rate_card_retrieval_service import (
    get_rate_card,
    RateCardNotFoundError,
    InvalidRateCardRequestError,
)


def test_retrieve_existing_rate_card():
    db = SessionLocal()

    try:
        expected = (
            db.query(RateCard)
            .filter(
                RateCard.business_section_id
                == settings.DEFAULT_BUSINESS_SECTION_ID
            )
            .first()
        )

        assert expected is not None
        assert expected.tier_id is not None

        result = get_rate_card(
            db,
            business_section_id=settings.DEFAULT_BUSINESS_SECTION_ID,
            role_id=expected.role_id,
            geo_location_id=expected.geo_location_id,
            tier_id=expected.tier_id,
            year=expected.year,
        )

        assert result.id == expected.id
        assert result.business_section_id == settings.DEFAULT_BUSINESS_SECTION_ID
        assert result.bill_rate == expected.bill_rate
        assert result.currency == expected.currency

    finally:
        db.close()


def test_retrieve_nonexistent_rate_card():
    db = SessionLocal()

    try:
        with pytest.raises(RateCardNotFoundError):
            get_rate_card(
                db,
                role_id=999999,
                geo_location_id=999999,
                tier_id=1,
                year=2099,
            )

    finally:
        db.close()


def test_tier_based_rate_card_retrieval():
    db = SessionLocal()

    try:
        expected = (
            db.query(RateCard)
            .filter(
                RateCard.business_section_id
                == settings.DEFAULT_BUSINESS_SECTION_ID,
                RateCard.tier_id == 2,
            )
            .first()
        )

        assert expected is not None

        result = get_rate_card(
            db,
            role_id=expected.role_id,
            geo_location_id=expected.geo_location_id,
            tier_id=2,
            year=expected.year,
        )

        assert result.id == expected.id
        assert result.tier_id == 2
        assert result.business_section_id == settings.DEFAULT_BUSINESS_SECTION_ID

    finally:
        db.close()


def test_missing_tier_is_rejected():
    db = SessionLocal()

    try:
        with pytest.raises(InvalidRateCardRequestError):
            get_rate_card(
                db,
                role_id=2,
                geo_location_id=2,
                tier_id=None,
                year=2025,
            )

    finally:
        db.close()
