
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

class QuoteLineCreate(BaseModel):
    line_number: int = Field(gt=0)
    role_id: int = Field(gt=0)
    business_section_id: int = Field(gt=0)
    geo_location_id: int = Field(gt=0)

    tier_id: int | None = Field(default=None, gt=0)
    employee_id: int | None = Field(default=None, gt=0)

    start_date: date | None = None
    end_date: date | None = None

    
class QuoteLineAssignment(BaseModel):
    # Provide an employee ID to assign, or null to unassign.
    employee_id: int | None


class QuoteLineResponse(BaseModel):
    id: int
    quote_id: int
    line_number: int

    # Position details
    position_type: str
    position_acc_id: str | None = None
    resource_name: str | None = None

    # Classification
    business_section_id: int | None = None
    role_id: int
    tier_id: int | None = None
    geo_location_id: int | None = None

    # Employee assignment
    employee_id: int | None = None
    status: str

    # Dates
    start_date: date | None = None
    end_date: date | None = None

    # Effort calculation
    effort_hours: Decimal | None = None
    calculated_effort_hours: Decimal | None = None
    monthly_working_hours: Decimal | None = None
    effort_convention: str | None = None

    # Rate and billing snapshots
    bill_rate: Decimal | None = None
    calculated_bill_rate: Decimal | None = None
    billing_amount: Decimal | None = None

    # Audit timestamps
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
