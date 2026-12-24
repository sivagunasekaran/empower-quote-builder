from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, or_, select
from fastapi.testclient import TestClient

from app.database.session import get_db
from app.main import app
from app.models.business_section.business_section import BusinessSection
from app.models.employee.employee import Employee
from app.models.position.position_registry import PositionRegistry
from app.models.quote.geo_location import GeoLocation
from app.models.quote.quote import Quote
from app.models.quote.quote_line import QuoteLine
from app.models.quote.tier import Tier
from app.models.role.role import Role
from app.services.position.position_registry_service import EmployeeAlreadyAssignedError
from app.services.quote import quote_line_service
from app.services.quote.effort_calculation_service import MONTHLY_WORKING_HOURS

START_DATE = date(2026, 1, 1)
END_DATE = date(2026, 3, 31)
TEST_BILL_RATE = Decimal("100.0000")
TEST_BILLING_AMOUNT = Decimal("10000.00")


@pytest.fixture
def quote_line_scenario(db, monkeypatch):
    """Create isolated quote-line data; clean up only rows created by this fixture."""
    monkeypatch.setattr(
        quote_line_service,
        "calculate_quote_line_billing",
        lambda **kwargs: (TEST_BILL_RATE, TEST_BILLING_AMOUNT),
    )

    role = db.scalar(
        select(Role).where(Role.status == "ACTIVE").order_by(Role.id).limit(1)
    )
    section = db.scalar(
        select(BusinessSection)
        .where(BusinessSection.status == "ACTIVE")
        .order_by(BusinessSection.id)
        .limit(1)
    )
    tier = db.scalar(
        select(Tier)
        .where(Tier.status == "ACTIVE", Tier.tier_name == "Standard")
        .order_by(Tier.id)
        .limit(1)
    )
    geographies = db.scalars(
        select(GeoLocation)
        .where(GeoLocation.status == "ACTIVE")
        .order_by(GeoLocation.id)
    ).all()
    geography = next(
        (item for item in geographies if item.geo_name in MONTHLY_WORKING_HOURS),
        None,
    )

    assert role is not None, "An ACTIVE role is required in the test database"
    assert section is not None, "An ACTIVE business section is required"
    assert tier is not None, "An ACTIVE Standard tier is required"
    assert geography is not None, (
        "An ACTIVE geography matching MONTHLY_WORKING_HOURS is required"
    )

    employee_ids = []
    quote_ids = []

    def make_employee(label="Integration Employee"):
        employee = Employee(
            acc_id=f"TEST-{uuid4().hex[:12]}",
            employee_name=f"{label}-{uuid4().hex[:6]}",
            status="ACTIVE",
        )
        db.add(employee)
        db.flush()
        employee_ids.append(employee.id)
        return employee

    def make_quote():
        quote = Quote(
            quote_number=f"TEST-{uuid4().hex[:12]}",
            status="DRAFT",
            year=2026,
            rate_card_year=2025,
            convention="ail",
            start_date=START_DATE,
            end_date=END_DATE,
        )
        db.add(quote)
        db.flush()
        quote_ids.append(quote.id)
        return quote

    def make_position(quote=None, employee=None, status="PROVISIONAL"):
        position = PositionRegistry(
            position_acc_id=None,
            employee_id=employee.id if employee else None,
            resource_name=employee.employee_name if employee else None,
            status=status,
            originating_quote_id=quote.id if quote else None,
        )
        db.add(position)
        db.flush()
        position.position_acc_id = f"ACC-{position.id:03d}"
        db.flush()
        return position

    def make_line(quote, line_number=1, position=None):
        if position is None:
            position = make_position(quote=quote)
        line = QuoteLine(
            quote_id=quote.id,
            line_number=line_number,
            position_type="NEW",
            position_acc_id=position.position_acc_id,
            role_id=role.id,
            business_section_id=section.id,
            tier_id=tier.id,
            geo_location_id=geography.id,
            employee_id=None,
            resource_name=None,
            status="UNSTAFFED",
            start_date=START_DATE,
            end_date=END_DATE,
            effort_hours=Decimal("100.00"),
            monthly_working_hours=Decimal("180.00"),
            effort_convention=quote.convention,
            bill_rate=TEST_BILL_RATE,
            billing_amount=TEST_BILLING_AMOUNT,
        )
        db.add(line)
        db.flush()
        return line

    def update_line(
        line,
        employee_id,
        *,
        effort_hours_override=None,
        bill_rate_override=None,
    ):
        return quote_line_service.update_quote_line(
            db=db,
            line_id=line.id,
            role_id=role.id,
            business_section_id=section.id,
            tier_id=tier.id,
            geo_location_id=geography.id,
            employee_id=employee_id,
            start_date=START_DATE,
            end_date=END_DATE,
            effort_hours_override=effort_hours_override,
            bill_rate_override=bill_rate_override,
        )

    yield {
        "db": db,
        "role": role,
        "section": section,
        "geography": geography,
        "tier": tier,
        "make_employee": make_employee,
        "make_quote": make_quote,
        "make_position": make_position,
        "make_line": make_line,
        "update_line": update_line,
    }

    # The services under test commit internally; cleanup must therefore be explicit.
    db.rollback()
    if quote_ids:
        db.execute(delete(QuoteLine).where(QuoteLine.quote_id.in_(quote_ids)))
        db.flush()

    registry_conditions = []
    if quote_ids:
        registry_conditions.append(
            PositionRegistry.originating_quote_id.in_(quote_ids)
        )
    if employee_ids:
        registry_conditions.append(PositionRegistry.employee_id.in_(employee_ids))
    if registry_conditions:
        db.execute(delete(PositionRegistry).where(or_(*registry_conditions)))
        db.flush()

    if quote_ids:
        db.execute(delete(Quote).where(Quote.id.in_(quote_ids)))
        db.flush()
    if employee_ids:
        db.execute(delete(Employee).where(Employee.id.in_(employee_ids)))
        db.flush()
    db.commit()


def registry_count(db, employee_id):
    return db.scalar(
        select(func.count())
        .select_from(PositionRegistry)
        .where(PositionRegistry.employee_id == employee_id)
    )


def test_existing_employee_reuses_permanent_acc_id_and_voids_unused_provisional(
    quote_line_scenario,
):
    s = quote_line_scenario
    db = s["db"]
    employee = s["make_employee"]("Existing")
    quote = s["make_quote"]()
    permanent = s["make_position"](employee=employee, status="ISSUED")
    provisional = s["make_position"](quote=quote)
    line = s["make_line"](quote, position=provisional)

    result = s["update_line"](line, employee.id)

    assert result.position_acc_id == permanent.position_acc_id
    assert result.position_type == "EXISTING"
    assert result.employee_id == employee.id
    assert result.resource_name == employee.employee_name
    assert result.status == "STAFFED"
    db.refresh(permanent)
    db.refresh(provisional)
    assert permanent.status == "ISSUED"
    assert permanent.employee_id == employee.id
    assert provisional.status == "VOID"
    assert registry_count(db, employee.id) == 1


def test_new_employee_is_registered_to_provisional_position(quote_line_scenario):
    s = quote_line_scenario
    db = s["db"]
    employee = s["make_employee"]("New")
    quote = s["make_quote"]()
    provisional = s["make_position"](quote=quote)
    line = s["make_line"](quote, position=provisional)

    assert registry_count(db, employee.id) == 0
    result = s["update_line"](line, employee.id)

    db.refresh(provisional)
    assert result.position_acc_id == provisional.position_acc_id
    assert result.position_type == "NEW"
    assert result.employee_id == employee.id
    assert result.resource_name == employee.employee_name
    assert result.status == "STAFFED"
    assert provisional.employee_id == employee.id
    assert provisional.resource_name == employee.employee_name
    assert provisional.status == "PROVISIONAL"
    assert registry_count(db, employee.id) == 1


def test_same_employee_cannot_be_assigned_to_two_lines_in_same_quote(
    quote_line_scenario,
):
    s = quote_line_scenario
    db = s["db"]
    employee = s["make_employee"]("Duplicate")
    quote = s["make_quote"]()
    first = s["make_line"](quote, line_number=1)
    second = s["make_line"](quote, line_number=2)

    first_result = s["update_line"](first, employee.id)
    assert first_result.employee_id == employee.id
    assert first_result.status == "STAFFED"

    with pytest.raises(EmployeeAlreadyAssignedError):
        s["update_line"](second, employee.id)

    db.expire_all()
    first = db.get(QuoteLine, first.id)
    second = db.get(QuoteLine, second.id)
    assert first.employee_id == employee.id
    assert first.status == "STAFFED"
    assert second.employee_id is None
    assert second.status == "UNSTAFFED"
    assert registry_count(db, employee.id) == 1


def test_unassign_preserves_permanent_mapping_and_allocates_fresh_provisional(
    quote_line_scenario,
):
    s = quote_line_scenario
    db = s["db"]
    employee = s["make_employee"]("Unassign")
    quote = s["make_quote"]()
    permanent = s["make_position"](employee=employee, status="ISSUED")
    original_provisional = s["make_position"](quote=quote)
    line = s["make_line"](quote, position=original_provisional)

    assigned = s["update_line"](line, employee.id)
    assert assigned.position_acc_id == permanent.position_acc_id

    unassigned = s["update_line"](assigned, None)

    db.refresh(permanent)
    db.refresh(original_provisional)
    assert unassigned.employee_id is None
    expected_resource = "TBD (01/01/2026 - 01/22/2026)"
    assert unassigned.resource_name == expected_resource
    assert unassigned.status == "UNSTAFFED"
    assert unassigned.position_type == "NEW"
    assert unassigned.start_date == START_DATE
    assert unassigned.end_date == date(2026, 1, 22)
    assert unassigned.position_acc_id not in (
        None,
        permanent.position_acc_id,
        original_provisional.position_acc_id,
    )

    fresh = db.scalar(
        select(PositionRegistry).where(
            PositionRegistry.position_acc_id == unassigned.position_acc_id
        )
    )
    assert fresh is not None
    assert fresh.employee_id is None
    assert fresh.resource_name == expected_resource
    assert fresh.status == "PROVISIONAL"
    assert permanent.employee_id == employee.id
    assert permanent.status == "ISSUED"
    assert original_provisional.status == "VOID"
    assert registry_count(db, employee.id) == 1


def test_new_unstaffed_line_defaults_to_three_weeks_from_quote_start(
    quote_line_scenario,
):
    s = quote_line_scenario
    quote = s["make_quote"]()

    line = quote_line_service.create_quote_line(
        db=s["db"],
        quote_number=quote.quote_number,
        line_number=1,
        role_id=s["role"].id,
        business_section_id=s["section"].id,
        geo_location_id=s["geography"].id,
        tier_id=s["tier"].id,
    )

    assert line.employee_id is None
    expected_resource = "TBD (01/01/2026 - 01/22/2026)"
    assert line.resource_name == expected_resource
    assert line.start_date == START_DATE
    assert line.end_date == date(2026, 1, 22)
    position = s["db"].scalar(
        select(PositionRegistry).where(
            PositionRegistry.position_acc_id == line.position_acc_id
        )
    )
    assert position is not None
    assert position.resource_name == expected_resource


def test_delete_quote_line_preserves_permanent_employee_mapping(quote_line_scenario):
    s = quote_line_scenario
    db = s["db"]
    employee = s["make_employee"]("Delete")
    quote = s["make_quote"]()
    permanent = s["make_position"](employee=employee, status="ISSUED")
    provisional = s["make_position"](quote=quote)
    line = s["make_line"](quote, position=provisional)
    line_id = line.id

    assigned = s["update_line"](line, employee.id)
    assert assigned.position_acc_id == permanent.position_acc_id

    assert quote_line_service.delete_quote_line(db=db, line_id=line_id) is True
    assert db.get(QuoteLine, line_id) is None

    db.refresh(permanent)
    db.refresh(provisional)
    assert permanent.employee_id == employee.id
    assert permanent.status == "ISSUED"
    assert provisional.status == "VOID"
    assert registry_count(db, employee.id) == 1


def test_shared_provisional_is_voided_only_after_last_line_reference(
    quote_line_scenario,
):
    s = quote_line_scenario
    db = s["db"]
    quote = s["make_quote"]()
    shared = s["make_position"](quote=quote)
    first = s["make_line"](quote, line_number=1, position=shared)
    second = s["make_line"](quote, line_number=2, position=shared)
    first_id, second_id = first.id, second.id
    shared_acc_id = shared.position_acc_id

    assert quote_line_service.delete_quote_line(db=db, line_id=first_id) is True
    db.refresh(shared)
    remaining = db.get(QuoteLine, second_id)
    assert shared.status == "PROVISIONAL"
    assert remaining is not None
    assert remaining.position_acc_id == shared_acc_id

    assert quote_line_service.delete_quote_line(db=db, line_id=second_id) is True
    db.refresh(shared)
    assert shared.status == "VOID"


def test_update_refreshes_effort_and_billing_snapshot(quote_line_scenario):
    s = quote_line_scenario
    quote = s["make_quote"]()
    line = s["make_line"](quote)

    result = s["update_line"](line, None)

    assert result.start_date == START_DATE
    assert result.end_date == END_DATE
    assert result.effort_hours is not None
    assert result.monthly_working_hours is not None
    assert result.bill_rate == TEST_BILL_RATE
    assert result.billing_amount == TEST_BILLING_AMOUNT


def test_update_saves_hours_and_rate_overrides_with_calculated_values(
    quote_line_scenario,
):
    s = quote_line_scenario
    quote = s["make_quote"]()
    line = s["make_line"](quote)

    result = s["update_line"](
        line,
        None,
        effort_hours_override=Decimal("120"),
        bill_rate_override=Decimal("50"),
    )

    assert result.effort_hours == Decimal("120")
    assert result.bill_rate == Decimal("50")
    assert result.calculated_effort_hours > 0
    assert result.calculated_effort_hours != result.effort_hours
    assert result.calculated_bill_rate == TEST_BILL_RATE
    assert result.billing_amount == Decimal("6000.00")


@pytest.mark.parametrize(
    ("hours_key", "rate_key"),
    [
        ("effort_hours", "bill_rate"),
        ("hours", "rate"),
        ("hrs", "rate"),
    ],
)
def test_put_quote_line_persists_hours_rate_and_billing_overrides(
    quote_line_scenario,
    hours_key,
    rate_key,
):
    s = quote_line_scenario
    db = s["db"]
    quote = s["make_quote"]()
    line = s["make_line"](quote)
    original_override = app.dependency_overrides.get(get_db)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).put(
            f"/api/v1/quote-lines/{line.id}",
            json={
                "role_id": s["role"].id,
                "business_section_id": s["section"].id,
                "tier_id": s["tier"].id,
                "geo_location_id": s["geography"].id,
                "employee_id": None,
                "start_date": START_DATE.isoformat(),
                "end_date": END_DATE.isoformat(),
                hours_key: 150,
                rate_key: 30,
            },
        )
    finally:
        if original_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = original_override

    assert response.status_code == 200
    response_line = response.json()
    assert Decimal(str(response_line["effort_hours"])) == Decimal("150")
    assert Decimal(str(response_line["bill_rate"])) == Decimal("30")
    assert Decimal(str(response_line["billing_amount"])) == Decimal("4500.00")

    db.refresh(line)
    assert line.effort_hours == Decimal("150.00")
    assert line.bill_rate == Decimal("30.0000")
    assert line.billing_amount == Decimal("4500.00")


def test_put_quote_line_calculates_values_when_optional_fields_are_omitted(
    quote_line_scenario,
):
    s = quote_line_scenario
    db = s["db"]
    quote = s["make_quote"]()
    line = s["make_line"](quote)
    original_override = app.dependency_overrides.get(get_db)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).put(
            f"/api/v1/quote-lines/{line.id}",
            json={
                "role_id": s["role"].id,
                "business_section_id": s["section"].id,
                "tier_id": s["tier"].id,
                "geo_location_id": s["geography"].id,
                "employee_id": None,
            },
        )
    finally:
        if original_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = original_override

    assert response.status_code == 200
    response_line = response.json()
    assert response_line["start_date"] == START_DATE.isoformat()
    assert response_line["end_date"] == date(2026, 1, 22).isoformat()
    assert Decimal(str(response_line["effort_hours"])) > 0
    assert Decimal(str(response_line["bill_rate"])) == TEST_BILL_RATE

    db.refresh(line)
    assert line.start_date == START_DATE
    assert line.end_date == date(2026, 1, 22)
    assert line.effort_hours > 0
    assert line.bill_rate == TEST_BILL_RATE


def test_failed_assignment_rolls_back_quote_line_update(quote_line_scenario):
    s = quote_line_scenario
    db = s["db"]
    employee = s["make_employee"]("Atomicity")
    quote = s["make_quote"]()
    first = s["make_line"](quote, line_number=1)
    second = s["make_line"](quote, line_number=2)

    s["update_line"](first, employee.id)
    # Establish a committed baseline before testing rollback.
    second.bill_rate = Decimal("42.0000")
    second.billing_amount = Decimal("4200.00")
    db.commit()

    # Reload the persisted baseline.
    db.refresh(second)

    original_values = (
        second.role_id,
        second.business_section_id,
        second.tier_id,
        second.geo_location_id,
        second.start_date,
        second.end_date,
        second.bill_rate,
        second.billing_amount,
    )
    with pytest.raises(EmployeeAlreadyAssignedError):
        s["update_line"](second, employee.id)

    db.expire_all()
    second = db.get(QuoteLine, second.id)
    assert second.employee_id is None
    assert (
        second.role_id,
        second.business_section_id,
        second.tier_id,
        second.geo_location_id,
        second.start_date,
        second.end_date,
        second.bill_rate,
        second.billing_amount,
    ) == original_values
