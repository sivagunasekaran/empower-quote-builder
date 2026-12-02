from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.quote.quote import QuoteCreate, QuoteResponse
from app.services.quote.quote_service import (
    create_quote,
    get_all_quotes,
    get_quote_by_number,
    DuplicateQuoteError,
)
from app.schemas.quote.quote_details import QuoteDetailsResponse

from app.services.quote.quote_details_service import (
    get_quote_details,
    QuoteNotFoundError,
)
from app.schemas.quote.quote_details import QuoteDetailsResponse

from app.services.quote.quote_details_service import (
    get_quote_details,
    QuoteNotFoundError,
)

from app.services.quote.quote_service import send_quote

from app.services.quote.quote_validation_service import (
    QuoteValidationError,
)

router = APIRouter(
    prefix="/quotes",
    tags=["Quotes"],
)

@router.post(
    "/",
    response_model=QuoteResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_quote(
    payload: QuoteCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_quote(
            db=db,
            quote_number=payload.quote_number,
            customer_name=payload.customer_name,
            delivery_lead=payload.delivery_lead,
            start_date=payload.start_date,
            end_date=payload.end_date,
            year=payload.year,
            budget=payload.budget,
            rate_card_year=payload.rate_card_year,
        )
    except DuplicateQuoteError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

@router.get(
    "/",
    response_model=list[QuoteResponse],
)
def list_quotes(
    db: Session = Depends(get_db),
):
    return get_all_quotes(db)


@router.get(
    "/{quote_number}",
    response_model=QuoteResponse,
)
def retrieve_quote(
    quote_number: str,
    db: Session = Depends(get_db),
):
    quote = get_quote_by_number(db, quote_number)

    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quote not found",
        )

    return quote

@router.get(
    "/{quote_number}/details",
    response_model=QuoteDetailsResponse,
)
def retrieve_quote_details(
    quote_number: str,
    db: Session = Depends(get_db),
):
    try:
        return get_quote_details(
            db=db,
            quote_number=quote_number,
        )

    except QuoteNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

@router.post(
    "/{quote_number}/send",
    response_model=QuoteResponse,
)
def submit_quote(
    quote_number: str,
    db: Session = Depends(get_db),
):
    try:
        return send_quote(
            db=db,
            quote_number=quote_number,
        )

    except QuoteValidationError as exc:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail={
                "message": "Quote validation failed",
                "errors": exc.errors,
            },
        )

    except ValueError as exc:
        db.rollback()

        message = str(exc)

        if message == "Quote not found":
            raise HTTPException(
                status_code=404,
                detail=message,
            )

        raise HTTPException(
            status_code=409,
            detail=message,
        )