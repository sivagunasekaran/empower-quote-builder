
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db

# Schemas
from app.schemas.quote.quote_line import (
    QuoteLineCreate,
    QuoteLineResponse,
)

from app.schemas.quote.quote_line_update import (
    QuoteLineCalculationPreviewRequest,
    QuoteLineUpdate,
)
from app.schemas.quote.quote_line_preview import (
    QuoteLineCalculationPreview,
)

# Quote line services
from app.services.quote.quote_line_service import (
    create_quote_line,
    get_quote_lines,
    preview_quote_line_calculation,
    update_quote_line,
    delete_quote_line,
    QuoteNotFoundError,
    QuoteLineNotFoundError,
    InvalidQuoteLineDataError,
    DuplicateQuoteLineError,
)

# Position registry exceptions
from app.services.position.position_registry_service import (
    EmployeeAlreadyAssignedError,
)


router = APIRouter(tags=["Quote Lines"])


# ==================================================
# CREATE QUOTE LINE
# ==================================================

@router.post(
    "/quotes/{quote_number}/lines",
    response_model=QuoteLineResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_quote_line(
    quote_number: str,
    payload: QuoteLineCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_quote_line(
            db=db,
            quote_number=quote_number,
            line_number=payload.line_number,
            role_id=payload.role_id,
            business_section_id=payload.business_section_id,
            geo_location_id=payload.geo_location_id,
            tier_id=payload.tier_id,
            employee_id=payload.employee_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )

    except EmployeeAlreadyAssignedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except QuoteNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InvalidQuoteLineDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except DuplicateQuoteLineError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


# ==================================================
# GET QUOTE LINES
# ==================================================

@router.get(
    "/quotes/{quote_number}/lines",
    response_model=list[QuoteLineResponse],
)
def list_quote_lines(
    quote_number: str,
    db: Session = Depends(get_db),
):
    try:
        return get_quote_lines(
            db=db,
            quote_number=quote_number,
        )

    except QuoteNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# ==================================================
# PREVIEW QUOTE LINE CALCULATION
# ==================================================

@router.post(
    "/quotes/{quote_number}/lines/preview",
    response_model=QuoteLineCalculationPreview,
)
def preview_line_calculation(
    quote_number: str,
    payload: QuoteLineCalculationPreviewRequest,
    db: Session = Depends(get_db),
):
    try:
        calculation = preview_quote_line_calculation(
            db=db,
            quote_number=quote_number,
            role_id=payload.role_id,
            business_section_id=payload.business_section_id,
            tier_id=payload.tier_id,
            geo_location_id=payload.geo_location_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            effort_hours_override=payload.effort_hours,
            bill_rate_override=payload.bill_rate,
        )
        return QuoteLineCalculationPreview(
            calculated_effort_hours=calculation.calculated_effort_hours,
            calculated_bill_rate=calculation.calculated_bill_rate,
            effort_hours=calculation.effort_hours,
            bill_rate=calculation.bill_rate,
            billing_amount=calculation.billing_amount,
        )
    except QuoteNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidQuoteLineDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


# ==================================================
# UPDATE COMPLETE QUOTE LINE
# ==================================================

@router.put(
    "/quote-lines/{line_id}",
    response_model=QuoteLineResponse,
)
def update_line(
    line_id: int,
    payload: QuoteLineUpdate,
    db: Session = Depends(get_db),
):
    try:
        return update_quote_line(
            db=db,
            line_id=line_id,
            role_id=payload.role_id,
            business_section_id=payload.business_section_id,
            tier_id=payload.tier_id,
            geo_location_id=payload.geo_location_id,
            employee_id=payload.employee_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            effort_hours_override=payload.effort_hours,
            bill_rate_override=payload.bill_rate,
        )



    except EmployeeAlreadyAssignedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except QuoteNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except QuoteLineNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except DuplicateQuoteLineError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except InvalidQuoteLineDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


# ==================================================
# DELETE QUOTE LINE
# ==================================================

@router.delete(
    "/quote-lines/{line_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_quote_line(
    line_id: int,
    db: Session = Depends(get_db),
):
    try:
        delete_quote_line(
            db=db,
            line_id=line_id,
        )

    except QuoteLineNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InvalidQuoteLineDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
