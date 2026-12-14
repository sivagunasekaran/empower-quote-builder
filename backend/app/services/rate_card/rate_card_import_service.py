
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.rate_card.rate_card import RateCard


class RateCardImportError(Exception):
    """Raised when a rate-card import cannot be completed."""


def create_rate_cards(
    db: Session,
    mapped_records: list[dict],
) -> dict:
    """
    Insert new rate cards and update existing rate cards.

    Existing records are matched using:
    business_section_id, role_id, geo_location_id,
    tier_key and year.
    """

    if not mapped_records:
        raise RateCardImportError("No rate-card records supplied.")

    try:
        input_keys = set()
        inserted_count = 0
        updated_count = 0
        skipped_count = 0

        for record in mapped_records:

            key = (
                record["business_section_id"],
                record["role_id"],
                record["geo_location_id"],
                record["tier_key"],
                record["year"],
            )

            if key in input_keys:
                raise RateCardImportError(
                    f"Duplicate Excel combination: {key}"
                )

            input_keys.add(key)

            bill_rate = Decimal(
                str(record["bill_rate"])
            ).quantize(Decimal("0.0001"))

            if not bill_rate.is_finite() or bill_rate <= 0:
                raise RateCardImportError(
                    f"Invalid bill rate: {bill_rate}"
                )

            currency = record["currency"].strip().upper()

            if len(currency) != 3:
                raise RateCardImportError(
                    f"Invalid currency: {currency}"
                )

            existing = (
                db.query(RateCard)
                .filter(
                    RateCard.business_section_id
                    == record["business_section_id"],
                    RateCard.role_id == record["role_id"],
                    RateCard.geo_location_id
                    == record["geo_location_id"],
                    RateCard.tier_key == record["tier_key"],
                    RateCard.year == record["year"],
                )
                .first()
            )

            if existing:
                changed = (
                    existing.bill_rate != bill_rate
                    or existing.currency != currency
                    or existing.tier_id != record["tier_id"]
                    or existing.escalation_percentage
                    != record["escalation_percentage"]
                )

                if changed:
                    existing.bill_rate = bill_rate
                    existing.currency = currency
                    existing.tier_id = record["tier_id"]
                    existing.escalation_percentage = (
                        record["escalation_percentage"]
                    )
                    existing.source_sheet = record["source_sheet"]
                    existing.source_year = record["source_year"]

                    updated_count += 1
                else:
                    skipped_count += 1

            else:
                db.add(
                    RateCard(
                        **{
                            **record,
                            "bill_rate": bill_rate,
                            "currency": currency,
                        }
                    )
                )

                inserted_count += 1

        db.commit()

        return {
            "success": True,
            "inserted_count": inserted_count,
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "message": "Rate-card import completed successfully.",
        }

    except Exception:
        db.rollback()
        raise
