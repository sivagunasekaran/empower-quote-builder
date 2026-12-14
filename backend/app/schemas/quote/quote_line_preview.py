from decimal import Decimal

from pydantic import BaseModel


class QuoteLineCalculationPreview(BaseModel):
    calculated_effort_hours: Decimal
    calculated_bill_rate: Decimal
    effort_hours: Decimal
    bill_rate: Decimal
    billing_amount: Decimal
