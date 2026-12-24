
from datetime import date, timedelta
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.quote.quote import Quote
from app.models.quote.quote_line import QuoteLine
from app.models.role.role import Role
from app.models.employee.employee import Employee
from app.models.quote.tier import Tier
from app.models.quote.geo_location import GeoLocation
from app.models.position.position_registry import PositionRegistry
from app.models.business_section.business_section import BusinessSection

from app.services.quote.effort_calculation_service import (
    calculate_effort,
    MONTHLY_WORKING_HOURS,
    EffortCalculationError,
)

from app.services.position.position_registry_service import (
    allocate_position_acc_id,
    assign_employee_to_position,
    EmployeeAlreadyAssignedError,
    PositionRegistryNotFoundError,
)

from app.services.quote.billing_calculation_service import (
    calculate_quote_line_billing,
    BillingCalculationError,
)
from decimal import Decimal, ROUND_HALF_UP

# --------------------------------------------------
# CUSTOM EXCEPTIONS
# --------------------------------------------------

class QuoteNotFoundError(Exception):
    pass


class QuoteLineNotFoundError(Exception):
    pass


class InvalidQuoteLineDataError(Exception):
    pass


class DuplicateQuoteLineError(Exception):
    pass


class QuoteLineCalculation(NamedTuple):
    start_date: date
    end_date: date
    calculated_effort_hours: Decimal
    monthly_working_hours: Decimal
    resolved_tier: Tier
    calculated_bill_rate: Decimal
    effort_hours: Decimal
    bill_rate: Decimal
    billing_amount: Decimal


def _format_unstaffed_resource_name(
    start_date: date | None,
    end_date: date | None,
) -> str:
    if start_date is None or end_date is None:
        return "TBD"
    return (
        f"TBD ({start_date:%m/%d/%Y} - {end_date:%m/%d/%Y})"
    )



# --------------------------------------------------
# MASTER DATA VALIDATION
# --------------------------------------------------

def _get_active_role(db: Session, role_id: int) -> Role:
    role = db.scalar(
        select(Role).where(
            Role.id == role_id,
            Role.status == "ACTIVE",
        )
    )

    if not role:
        raise InvalidQuoteLineDataError(
            "Role does not exist or is inactive"
        )

    return role


def _get_active_employee(db: Session, employee_id: int) -> Employee:
    employee = db.scalar(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.status == "ACTIVE",
        )
    )

    if not employee:
        raise InvalidQuoteLineDataError(
            "Employee does not exist or is inactive"
        )

    return employee


def _get_active_tier(db: Session, tier_id: int) -> Tier:
    tier = db.scalar(
        select(Tier).where(
            Tier.id == tier_id,
            Tier.status == "ACTIVE",
        )
    )

    if not tier:
        raise InvalidQuoteLineDataError(
            "Tier does not exist or is inactive"
        )

    return tier


def _get_active_geo_location(
    db: Session,
    geo_location_id: int,
) -> GeoLocation:
    geo = db.scalar(
        select(GeoLocation).where(
            GeoLocation.id == geo_location_id,
            GeoLocation.status == "ACTIVE",
        )
    )

    if not geo:
        raise InvalidQuoteLineDataError(
            "Geography does not exist or is inactive"
        )

    return geo


def _get_active_business_section(
    db: Session,
    business_section_id: int,
) -> BusinessSection:
    section = db.scalar(
        select(BusinessSection).where(
            BusinessSection.id == business_section_id,
            BusinessSection.status == "ACTIVE",
        )
    )

    if not section:
        raise InvalidQuoteLineDataError(
            "Business section does not exist or is inactive"
        )

    return section


# --------------------------------------------------
# TIER RESOLUTION
# --------------------------------------------------

def _resolve_quote_line_tier(
    db: Session,
    business_section: BusinessSection,
    tier_id: int | None,
) -> Tier:
    """
    Tier-enabled sections require an explicit tier.

    Tierless sections automatically use Standard.
    """

    if business_section.supports_tiers:
        if tier_id is None:
            raise InvalidQuoteLineDataError(
                f"Tier selection is required for "
                f"{business_section.section_name}."
            )

        return _get_active_tier(db, tier_id)

    standard_tier = db.scalar(
        select(Tier).where(
            Tier.tier_name == "Standard",
            Tier.status == "ACTIVE",
        )
    )

    if not standard_tier:
        raise InvalidQuoteLineDataError(
            "Active Standard tier is not configured."
        )

    if tier_id is not None:
        supplied_tier = _get_active_tier(db, tier_id)

        if supplied_tier.id != standard_tier.id:
            raise InvalidQuoteLineDataError(
                f"{business_section.section_name} "
                "only supports the Standard tier."
            )

    return standard_tier


# --------------------------------------------------
# EFFORT CALCULATION
# --------------------------------------------------

def calculate_quote_line_effort(
    *,
    quote: Quote,
    geo_location: GeoLocation,
    start_date: date | None,
    end_date: date | None,
):
    effective_start_date = start_date or quote.start_date
    effective_end_date = end_date or quote.end_date

    if not effective_start_date or not effective_end_date:
        raise InvalidQuoteLineDataError(
            "Start date and end date are required. "
            "Provide position dates or configure quote dates."
        )

    geography = geo_location.geo_name

    if geography not in MONTHLY_WORKING_HOURS:
        raise InvalidQuoteLineDataError(
            f"Unsupported geography: {geography}"
        )

    try:
        effort_hours = calculate_effort(
            start_date=effective_start_date,
            end_date=effective_end_date,
            geography=geography,
            convention=quote.convention,
        )

    except EffortCalculationError as exc:
        raise InvalidQuoteLineDataError(str(exc)) from exc

    monthly_hours = MONTHLY_WORKING_HOURS[geography]

    return (
        effective_start_date,
        effective_end_date,
        effort_hours,
        monthly_hours,
    )

# --------------------------------------------------
# BILLING CALCULATION
# --------------------------------------------------

def calculate_quote_line_amount(
    db: Session,
    *,
    quote: Quote,
    business_section_id: int,
    role_id: int,
    geo_location_id: int,
    tier_id: int,
    effort_hours: Decimal,
) -> tuple[Decimal, Decimal]:
    """Calculate billing using role, geography, tier and rate-card year."""
    if quote.rate_card_year is None:
        raise InvalidQuoteLineDataError(
            "Rate-card year is not configured for this quote."
        )

    try:
        return calculate_quote_line_billing(
            db=db,
            business_section_id=business_section_id,
            role_id=role_id,
            geo_location_id=geo_location_id,
            tier_id=tier_id,
            year=quote.rate_card_year,
            effort_hours=effort_hours,
        )
    except BillingCalculationError as exc:
        raise InvalidQuoteLineDataError(str(exc)) from exc


def _calculate_quote_line_values(
    db: Session,
    *,
    quote: Quote,
    role_id: int,
    business_section_id: int,
    tier_id: int | None,
    geo_location_id: int,
    start_date: date | None,
    end_date: date | None,
    effort_hours_override: Decimal | None,
    bill_rate_override: Decimal | None,
) -> QuoteLineCalculation:
    if quote.rate_card_year is None:
        raise InvalidQuoteLineDataError(
            "Rate-card year is not configured for this quote."
        )

    _get_active_role(db, role_id)
    business_section = _get_active_business_section(db, business_section_id)
    geo_location = _get_active_geo_location(db, geo_location_id)
    resolved_tier = _resolve_quote_line_tier(db, business_section, tier_id)

    (
        calculated_start_date,
        calculated_end_date,
        calculated_effort_hours,
        monthly_hours,
    ) = calculate_quote_line_effort(
        quote=quote,
        geo_location=geo_location,
        start_date=start_date,
        end_date=end_date,
    )

    calculated_bill_rate, calculated_billing_amount = calculate_quote_line_amount(
        db,
        quote=quote,
        business_section_id=business_section_id,
        role_id=role_id,
        geo_location_id=geo_location_id,
        tier_id=resolved_tier.id,
        effort_hours=calculated_effort_hours,
    )

    effort_hours = calculated_effort_hours
    if effort_hours_override is not None:
        effort_hours = Decimal(str(effort_hours_override)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
        if not effort_hours.is_finite() or effort_hours <= 0:
            raise InvalidQuoteLineDataError(
                "Effort hours must be a valid positive number."
            )

    bill_rate = calculated_bill_rate
    if bill_rate_override is not None:
        bill_rate = Decimal(str(bill_rate_override)).quantize(
            Decimal("0.0001"),
            rounding=ROUND_HALF_UP,
        )
        if not bill_rate.is_finite() or bill_rate <= 0:
            raise InvalidQuoteLineDataError(
                "Bill rate must be a valid positive number."
            )

    if effort_hours_override is None and bill_rate_override is None:
        billing_amount = calculated_billing_amount
    else:
        billing_amount = (effort_hours * bill_rate).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    return QuoteLineCalculation(
        calculated_start_date,
        calculated_end_date,
        calculated_effort_hours,
        monthly_hours,
        resolved_tier,
        calculated_bill_rate,
        effort_hours,
        bill_rate,
        billing_amount,
    )


# --------------------------------------------------
# QUOTE VALIDATION
# --------------------------------------------------

def _get_draft_quote_for_update(
    db: Session,
    quote_number: str,
) -> Quote:
    quote = db.scalar(
        select(Quote)
        .where(Quote.quote_number == quote_number)
        .with_for_update()
    )

    if not quote:
        raise QuoteNotFoundError("Quote not found")

    if quote.status != "DRAFT":
        raise InvalidQuoteLineDataError(
            "Only DRAFT quotes can be modified"
        )

    return quote


def preview_quote_line_calculation(
    db: Session,
    *,
    quote_number: str,
    role_id: int,
    business_section_id: int,
    tier_id: int | None,
    geo_location_id: int,
    start_date: date | None,
    end_date: date | None,
    effort_hours_override: Decimal | None,
    bill_rate_override: Decimal | None,
) -> QuoteLineCalculation:
    quote = db.scalar(
        select(Quote).where(Quote.quote_number == quote_number)
    )
    if quote is None:
        raise QuoteNotFoundError("Quote not found")
    if quote.status != "DRAFT":
        raise InvalidQuoteLineDataError(
            "Only DRAFT quotes can be modified"
        )

    return _calculate_quote_line_values(
        db,
        quote=quote,
        role_id=role_id,
        business_section_id=business_section_id,
        tier_id=tier_id,
        geo_location_id=geo_location_id,
        start_date=start_date,
        end_date=end_date,
        effort_hours_override=effort_hours_override,
        bill_rate_override=bill_rate_override,
    )


def _get_editable_quote_line(
    db: Session,
    line_id: int,
) -> QuoteLine:
    """
    Lock records in a consistent order:
    parent quote first, then quote line.
    """

    # Step 1: Find the parent quote ID.
    quote_id = db.scalar(
        select(QuoteLine.quote_id)
        .where(QuoteLine.id == line_id)
    )

    if quote_id is None:
        raise QuoteLineNotFoundError("Quote line not found")

    # Step 2: Lock the parent quote.
    quote = db.scalar(
        select(Quote)
        .where(Quote.id == quote_id)
        .with_for_update()
    )

    if not quote:
        raise QuoteNotFoundError("Associated quote not found")

    if quote.status != "DRAFT":
        raise InvalidQuoteLineDataError(
            "Only DRAFT quotes can be modified"
        )

    # Step 3: Lock the quote line.
    line = db.scalar(
        select(QuoteLine)
        .where(
            QuoteLine.id == line_id,
            QuoteLine.quote_id == quote_id,
        )
        .with_for_update()
    )

    if not line:
        raise QuoteLineNotFoundError("Quote line not found")

    return line

# --------------------------------------------------
# CREATE QUOTE LINE
# --------------------------------------------------

def create_quote_line(
    db: Session,
    quote_number: str,
    line_number: int,
    role_id: int,
    business_section_id: int,
    geo_location_id: int,
    tier_id: int | None = None,
    employee_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    """
    Create a quote line.

    Business rules:
    1. Only DRAFT quotes can be modified.
    2. Role, business section and geography must be active.
    3. A valid tier must be resolved for rate-card lookup.
    4. Rate-card lookup uses:
       role_id + geo_location_id + tier_id + rate_card_year.
    5. Business section is stored for classification only.
    6. Billing is calculated before creating the quote line.
    7. A provisional ACC ID is allocated for the new position.
    8. If an employee is supplied, assign_employee_to_position()
       handles existing and new employee mappings.
    9. All operations are committed in one transaction.
    """

    try:
        # --------------------------------------------------
        # 1. Retrieve and lock the draft quote
        # --------------------------------------------------
        quote = _get_draft_quote_for_update(
            db=db,
            quote_number=quote_number,
        )

        if employee_id is None:
            start_date = start_date or quote.start_date
            if end_date is None and start_date is not None:
                end_date = start_date + timedelta(weeks=3)

        # --------------------------------------------------
        # 2. Validate rate-card year
        # --------------------------------------------------
        if quote.rate_card_year is None:
            raise InvalidQuoteLineDataError(
                "Rate-card year is not configured for this quote."
            )

        # --------------------------------------------------
        # 3. Validate active master data
        # --------------------------------------------------
        _get_active_role(
            db=db,
            role_id=role_id,
        )

        business_section = _get_active_business_section(
            db=db,
            business_section_id=business_section_id,
        )

        geo_location = _get_active_geo_location(
            db=db,
            geo_location_id=geo_location_id,
        )

        # --------------------------------------------------
        # 4. Resolve tier
        # --------------------------------------------------
        resolved_tier = _resolve_quote_line_tier(
            db=db,
            business_section=business_section,
            tier_id=tier_id,
        )

        if resolved_tier is None:
            raise InvalidQuoteLineDataError(
                "A valid tier is required for rate-card calculation."
            )

        # --------------------------------------------------
        # 5. Calculate effort
        # --------------------------------------------------
        (
            effective_start_date,
            effective_end_date,
            effort_hours,
            monthly_hours,
        ) = calculate_quote_line_effort(
            quote=quote,
            geo_location=geo_location,
            start_date=start_date,
            end_date=end_date,
        )

        # --------------------------------------------------
        # 6. Calculate billing
        # --------------------------------------------------
        bill_rate, billing_amount = calculate_quote_line_billing(
            db=db,
            business_section_id=business_section_id,
            role_id=role_id,
            geo_location_id=geo_location_id,
            tier_id=resolved_tier.id,
            year=quote.rate_card_year,
            effort_hours=effort_hours,
        )

        # --------------------------------------------------
        # 7. Create quote line
        # --------------------------------------------------
        line = QuoteLine(
            quote_id=quote.id,
            line_number=line_number,

            position_type="NEW",
            position_acc_id=None,

            role_id=role_id,
            business_section_id=business_section_id,
            geo_location_id=geo_location_id,
            tier_id=resolved_tier.id,

            employee_id=None,
            resource_name=_format_unstaffed_resource_name(
                effective_start_date,
                effective_end_date,
            ),

            status="UNSTAFFED",

            start_date=effective_start_date,
            end_date=effective_end_date,

            effort_hours=effort_hours,
            calculated_effort_hours=effort_hours,
            monthly_working_hours=monthly_hours,
            effort_convention=quote.convention,

            bill_rate=bill_rate,
            calculated_bill_rate=bill_rate,
            billing_amount=billing_amount,
        )

        db.add(line)
        db.flush()

        # --------------------------------------------------
        # 8. Allocate provisional position ACC ID
        # --------------------------------------------------
        allocate_position_acc_id(
            db=db,
            quote_line_id=line.id,
        )

        # --------------------------------------------------
        # 9. Assign employee if provided
        # --------------------------------------------------
        if employee_id is not None:
            assign_employee_to_position(
                db=db,
                quote_line_id=line.id,
                employee_id=employee_id,
            )

        # --------------------------------------------------
        # 10. Commit transaction
        # --------------------------------------------------
        db.commit()
        db.refresh(line)

        return line

    except IntegrityError as exc:
        db.rollback()

        error_text = str(getattr(exc, "orig", exc))

        if "uq_quote_lines_quote_id_line_number" in error_text:
            raise DuplicateQuoteLineError(
                f"Line number {line_number} already exists "
                f"for quote {quote_number}."
            ) from exc

        if "uq_quote_lines_quote_employee" in error_text:
            raise EmployeeAlreadyAssignedError(
                "This employee is already assigned to another line "
                "in this quote."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise

# --------------------------------------------------
# GET QUOTE LINES
# --------------------------------------------------

def get_quote_lines(
    db: Session,
    quote_number: str,
):
    quote = db.scalar(
        select(Quote).where(
            Quote.quote_number == quote_number
        )
    )

    if not quote:
        raise QuoteNotFoundError("Quote not found")

    statement = (
        select(QuoteLine)
        .where(QuoteLine.quote_id == quote.id)
        .order_by(QuoteLine.line_number)
    )

    return list(db.scalars(statement).all())


# --------------------------------------------------
# UNIFIED QUOTE LINE UPDATE
# --------------------------------------------------

def _void_unused_provisional_position(
    db: Session,
    position: PositionRegistry | None,
    position_acc_id: str | None,
) -> None:
    """Void a provisional position only when no line references it."""
    if (
        position is None
        or position.status != "PROVISIONAL"
        or position.employee_id is not None
        or position_acc_id is None
    ):
        return

    remaining_reference = db.scalar(
        select(QuoteLine.id)
        .where(QuoteLine.position_acc_id == position_acc_id)
        .limit(1)
    )

    if remaining_reference is None:
        position.status = "VOID"


def _apply_employee_assignment(
    db: Session,
    *,
    line: QuoteLine,
    employee_id: int | None,
) -> None:
    """Apply assignment changes without committing; caller owns transaction."""
    old_position_acc_id = line.position_acc_id
    current_position = None

    if old_position_acc_id:
        current_position = db.scalar(
            select(PositionRegistry)
            .where(PositionRegistry.position_acc_id == old_position_acc_id)
            .with_for_update()
        )
        if current_position is None:
            raise PositionRegistryNotFoundError(
                f"Position {old_position_acc_id} was not found"
            )

    # Explicit null means unassign and allocate a fresh provisional position.
    if employee_id is None:
        line.employee_id = None
        line.resource_name = _format_unstaffed_resource_name(
            line.start_date,
            line.end_date,
        )
        line.status = "UNSTAFFED"
        line.position_acc_id = None
        line.position_type = "NEW"
        db.flush()

        allocate_position_acc_id(db=db, quote_line_id=line.id)
        _void_unused_provisional_position(
            db, current_position, old_position_acc_id
        )
        return

    _get_active_employee(db, employee_id)

    employee_position = db.scalar(
        select(PositionRegistry)
        .where(PositionRegistry.employee_id == employee_id)
        .with_for_update()
    )

    # A new employee needs an available provisional position.
    # An employee with a permanent mapping will reuse that mapping in
    # assign_employee_to_position().
    if employee_position is None:
        needs_new_position = (
            current_position is None
            or current_position.status != "PROVISIONAL"
            or (
                current_position.employee_id is not None
                and current_position.employee_id != employee_id
            )
        )

        if needs_new_position:
            line.position_acc_id = None
            db.flush()
            allocate_position_acc_id(db=db, quote_line_id=line.id)
            _void_unused_provisional_position(
                db, current_position, old_position_acc_id
            )

    # This service validates quote-level duplicate assignment and handles
    # permanent ACC ID reuse. It must not commit its own transaction.
    assign_employee_to_position(
        db=db,
        quote_line_id=line.id,
        employee_id=employee_id,
    )


def update_quote_line(
    db: Session,
    *,
    line_id: int,
    role_id: int,
    business_section_id: int,
    tier_id: int | None,
    geo_location_id: int,
    employee_id: int | None,
    start_date: date | None, 
    end_date: date | None,
    effort_hours_override: Decimal | None,
    bill_rate_override: Decimal | None,
) -> QuoteLine:
    """Replace all editable quote-line values in one atomic transaction."""
    try:
        # Locks parent quote first, then quote line; also verifies DRAFT status.
        line = _get_editable_quote_line(db, line_id)
        quote = db.get(Quote, line.quote_id)
        if quote is None:
            raise QuoteNotFoundError("Associated quote not found")

        if employee_id is None and (
            line.employee_id is not None
            or (start_date is None and end_date is None)
        ):
            start_date = quote.start_date
            if start_date is not None:
                end_date = start_date + timedelta(weeks=3)

        calculation = _calculate_quote_line_values(
            db,
            quote=quote,
            role_id=role_id,
            business_section_id=business_section_id,
            tier_id=tier_id,
            geo_location_id=geo_location_id,
            start_date=start_date,
            end_date=end_date,
            effort_hours_override=effort_hours_override,
            bill_rate_override=bill_rate_override,
        )

        # Apply classification, dates, effort and billing snapshots.
        line.role_id = role_id
        line.business_section_id = business_section_id
        line.tier_id = calculation.resolved_tier.id
        line.geo_location_id = geo_location_id
        line.start_date = calculation.start_date
        line.end_date = calculation.end_date
        line.effort_hours = calculation.effort_hours
        line.calculated_effort_hours = calculation.calculated_effort_hours
        line.monthly_working_hours = calculation.monthly_working_hours
        line.effort_convention = quote.convention
        line.bill_rate = calculation.bill_rate
        line.calculated_bill_rate = calculation.calculated_bill_rate
        line.billing_amount = calculation.billing_amount

        # Assignment is part of the same transaction. Any error rolls back
        # the classification and billing changes above as well.
        _apply_employee_assignment(
            db,
            line=line,
            employee_id=employee_id,
        )

        db.commit()
        db.refresh(line)
        return line

    except IntegrityError as exc:
        db.rollback()
        error_text = str(getattr(exc, "orig", exc))

        if "uq_quote_lines_quote_employee" in error_text:
            raise EmployeeAlreadyAssignedError(
                "This employee is already assigned to another line in this quote."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# DELETE QUOTE LINE
# --------------------------------------------------

def delete_quote_line(
    db: Session,
    line_id: int,
):
    try:
        line = _get_editable_quote_line(db, line_id)

        position = None

        if line.position_acc_id:
            position = db.scalar(
                select(PositionRegistry)
                .where(
                    PositionRegistry.position_acc_id
                    == line.position_acc_id
                )
                .with_for_update()
            )

        position_acc_id = line.position_acc_id

        db.delete(line)
        db.flush()

        if (
            position
            and position.status == "PROVISIONAL"
            and position.employee_id is None
        ):
            remaining_reference = db.scalar(
                select(QuoteLine.id)
                .where(
                    QuoteLine.position_acc_id == position_acc_id
                )
                .limit(1)
            )

            if remaining_reference is None:
                # Void only an unused provisional position.
                # Never remove a permanent employee registry mapping.
                position.status = "VOID"

        db.commit()

        return True

    except Exception:
        db.rollback()
        raise


