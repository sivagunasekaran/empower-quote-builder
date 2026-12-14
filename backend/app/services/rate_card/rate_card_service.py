
from sqlalchemy.orm import Session

from app.models.business_section.business_section import BusinessSection
from app.models.role.role import Role
from app.models.quote.geo_location import GeoLocation
from app.models.quote.tier import Tier

from app.services.rate_card.excel_parser import (
    parse_rate_card_workbook,
)

from app.services.rate_card.master_data_sync_service import (
    preview_missing_roles,
    create_missing_roles,
    preview_missing_business_sections,
    create_missing_business_sections,
)

from app.services.rate_card.rate_card_mapping_service import (
    build_rate_card_mapping_preview,
)

from app.services.rate_card.rate_card_import_service import (
    create_rate_cards,
)


def _build_import_preview(db: Session, parsed: dict) -> dict:
    """Build a mapping preview using parsed Excel records."""

    records = parsed["records"]

    missing_roles = preview_missing_roles(db, records)

    missing_sections = preview_missing_business_sections(
        db, records
    )

    mapping_preview = build_rate_card_mapping_preview(
        db,
        records,
        BusinessSection=BusinessSection,
        Role=Role,
        GeoLocation=GeoLocation,
        Tier=Tier,
    )

    return {
        "total_records": parsed["total_records"],
        "warnings": parsed["warnings"],
        "missing_roles": missing_roles,
        "missing_business_sections": missing_sections,
        "mapping_preview": mapping_preview,
    }


def preview_rate_card_import(db: Session) -> dict:
    """
    Read Excel data and generate an import preview.

    This function does not commit database changes.
    """

    parsed = parse_rate_card_workbook()

    return _build_import_preview(db, parsed)


def import_rate_cards(db: Session) -> dict:
    """
    Import Accenture Excel rate cards.

    Automatically creates missing business sections and roles.
    Existing master records are preserved.
    """

    try:
        # 1. Parse Excel workbook.
        parsed = parse_rate_card_workbook()
        records = parsed["records"]

        if not records:
            raise ValueError(
                "No valid rate-card records found in Excel."
            )

        # 2. Create missing business sections.
        inserted_sections = create_missing_business_sections(
            db, records
        )

        # 3. Create missing roles.
        missing_roles = preview_missing_roles(db, records)

        inserted_roles = create_missing_roles(
            db, missing_roles
        )

        # 4. Generate mapping preview after master-data sync.
        preview = _build_import_preview(db, parsed)

        mapping = preview["mapping_preview"]

        if not mapping["is_valid"]:
            raise ValueError(
                "Rate-card mapping contains invalid records. "
                "Import cancelled. Check missing or ambiguous "
                "master data."
            )

        # 5. Import rate cards.
        result = create_rate_cards(
            db,
            mapping["mapped_data"],
        )

        return {
            **result,
            "total_records": parsed["total_records"],
            "inserted_roles": inserted_roles,
            "inserted_business_sections": inserted_sections,
            "warnings": parsed["warnings"],
        }

    except Exception:
        db.rollback()
        raise
