from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.business_section.business_section import BusinessSection

from app.schemas.quote.master_data import (
    BusinessSectionResponse,
    TierResponse,
    GeoLocationResponse,
)

from app.services.quote.master_data_service import (
    get_active_tiers,
    get_active_geo_locations,
)

router = APIRouter(
    prefix="/master-data",
    tags=["Master Data"],
)


@router.get(
    "/tiers",
    response_model=list[TierResponse],
)
def list_tiers(db: Session = Depends(get_db)):
    return get_active_tiers(db)


@router.get(
    "/geo-locations",
    response_model=list[GeoLocationResponse],
)
def list_geo_locations(db: Session = Depends(get_db)):
    return get_active_geo_locations(db)


@router.get(
    "/business-sections",
    response_model=list[BusinessSectionResponse],
)
def list_business_sections(db: Session = Depends(get_db)):
    return (
        db.query(BusinessSection)
        .filter(BusinessSection.status == "ACTIVE")
        .order_by(BusinessSection.id)
        .all()
    )