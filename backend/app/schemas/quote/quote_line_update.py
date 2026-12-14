
from datetime import date
from decimal import Decimal

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class QuoteLineSelection(BaseModel):
    role_id: int = Field(gt=0)
    business_section_id: int = Field(gt=0)
    geo_location_id: int = Field(gt=0)

    tier_id: int | None
    employee_id: int | None

    start_date: date | None = None
    end_date: date | None = None


    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "End date cannot be earlier than start date."
            )

        return self


class QuoteLineUpdate(QuoteLineSelection):
    effort_hours: Decimal | None = Field(
        default=None,
        validation_alias=AliasChoices("effort_hours", "hours", "hrs"),
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    bill_rate: Decimal | None = Field(
        default=None,
        validation_alias=AliasChoices("bill_rate", "rate"),
        gt=0,
        max_digits=12,
        decimal_places=4,
    )


class QuoteLineCalculationPreviewRequest(QuoteLineSelection):
    effort_hours: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    bill_rate: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=4,
    )
