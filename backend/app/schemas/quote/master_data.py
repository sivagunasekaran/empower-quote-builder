from pydantic import BaseModel, ConfigDict


class BusinessSectionResponse(BaseModel):
    id: int
    section_name: str
    supports_tiers: bool
    status: str

    model_config = ConfigDict(from_attributes=True)


class TierResponse(BaseModel):
    id: int
    tier_name: str
    status: str

    model_config = ConfigDict(from_attributes=True)


class GeoLocationResponse(BaseModel):
    id: int
    geo_name: str
    status: str

    model_config = ConfigDict(from_attributes=True)