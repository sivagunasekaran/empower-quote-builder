from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.quote import quote_line_service


@pytest.mark.parametrize(
    ("hours_override", "rate_override", "expected_billing"),
    [
        (None, None, Decimal("31112.55")),
        (Decimal("760"), Decimal("43"), Decimal("32680.00")),
    ],
)
def test_quote_line_calculation_preview_bills_current_values(
    monkeypatch,
    hours_override,
    rate_override,
    expected_billing,
):
    tier = SimpleNamespace(id=1)
    geo_location = SimpleNamespace()
    monkeypatch.setattr(
        quote_line_service,
        "_get_active_role",
        lambda *_args: None,
    )
    monkeypatch.setattr(
        quote_line_service,
        "_get_active_business_section",
        lambda *_args: SimpleNamespace(),
    )
    monkeypatch.setattr(
        quote_line_service,
        "_get_active_geo_location",
        lambda *_args: geo_location,
    )
    monkeypatch.setattr(
        quote_line_service,
        "_resolve_quote_line_tier",
        lambda *_args: tier,
    )
    monkeypatch.setattr(
        quote_line_service,
        "calculate_quote_line_effort",
        lambda **_kwargs: (
            date(2026, 1, 1),
            date(2026, 3, 31),
            Decimal("735"),
            Decimal("180"),
        ),
    )
    monkeypatch.setattr(
        quote_line_service,
        "calculate_quote_line_amount",
        lambda *_args, **_kwargs: (
            Decimal("42.33"),
            Decimal("31112.55"),
        ),
    )

    calculation = quote_line_service._calculate_quote_line_values(
        None,
        quote=SimpleNamespace(rate_card_year=2026),
        role_id=1,
        business_section_id=1,
        tier_id=1,
        geo_location_id=1,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
        effort_hours_override=hours_override,
        bill_rate_override=rate_override,
    )

    assert calculation.calculated_effort_hours == Decimal("735")
    assert calculation.calculated_bill_rate == Decimal("42.33")
    assert calculation.billing_amount == expected_billing
