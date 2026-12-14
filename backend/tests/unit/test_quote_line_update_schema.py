from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.quote.quote_line_update import QuoteLineUpdate


def quote_line_payload(**overrides):
    payload = {
        "role_id": 1,
        "business_section_id": 1,
        "geo_location_id": 1,
        "tier_id": None,
        "employee_id": None,
        "start_date": date(2026, 1, 1),
        "end_date": date(2026, 1, 31),
    }
    return {**payload, **overrides}


def test_quote_line_update_accepts_positive_hour_and_rate_overrides():
    payload = QuoteLineUpdate(
        **quote_line_payload(
            effort_hours=Decimal("735.25"),
            bill_rate=Decimal("42.3333"),
        )
    )

    assert payload.effort_hours == Decimal("735.25")
    assert payload.bill_rate == Decimal("42.3333")


def test_quote_line_update_defaults_optional_calculated_values_and_dates():
    payload = quote_line_payload()
    payload.pop("start_date")
    payload.pop("end_date")

    update = QuoteLineUpdate(**payload)

    assert update.start_date is None
    assert update.end_date is None
    assert update.effort_hours is None
    assert update.bill_rate is None


@pytest.mark.parametrize(
    ("hours_key", "rate_key"),
    [
        ("hours", "rate"),
        ("hrs", "rate"),
    ],
)
def test_quote_line_update_accepts_hours_and_rate_aliases(hours_key, rate_key):
    payload = QuoteLineUpdate(
        **quote_line_payload(
            **{
                hours_key: Decimal("150"),
                rate_key: Decimal("30"),
            }
        )
    )

    assert payload.effort_hours == Decimal("150")
    assert payload.bill_rate == Decimal("30")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("effort_hours", Decimal("0")),
        ("effort_hours", Decimal("1.001")),
        ("bill_rate", Decimal("0")),
        ("bill_rate", Decimal("42.33333")),
    ],
)
def test_quote_line_update_rejects_invalid_overrides(field, value):
    with pytest.raises(ValidationError):
        QuoteLineUpdate(**quote_line_payload(**{field: value}))
