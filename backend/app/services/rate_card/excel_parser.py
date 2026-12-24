
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook

from app.database.session import SessionLocal
from app.models.role.role import Role
from app.models.business_section.business_section import BusinessSection
from app.models.rate_card.rate_card import RateCard
from app.models.quote.geo_location import GeoLocation
from app.models.quote.tier import Tier


# --------------------------------------------------
# EXCEL CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[3]

EXCEL_FILE_PATH = BASE_DIR / "Dummy-Accenture Rate Card 2025.xlsx"

WORKSHEET_NAME = "Global Rate Card Dummy"

SECTIONS = {
    "Application Delivery": {
        "start_row": 4,
        "end_row": 34,
        "has_tiers": True,
    },
    "Systems Integration Delivery": {
        "start_row": 40,
        "end_row": 46,
        "has_tiers": False,
    },
    "Management Consulting": {
        "start_row": 52,
        "end_row": 58,
        "has_tiers": False,
    },
}

YEAR_BLOCKS = {
    2023: {
        "role_col": 1,
        "geographies": {
            "India": {"standard": 2, "premium": 3},
            "US": {"standard": 4, "premium": 5},
            "Mexico": {"standard": 6, "premium": 7},
        },
        "escalation": {},
    },
    2024: {
        "role_col": 9,
        "geographies": {
            "India": {"standard": 10, "premium": 11},
            "US": {"standard": 12, "premium": 13},
            "Mexico": {"standard": 14, "premium": 15},
        },
        "escalation": {
            "India": Decimal("6.00"),
            "US": Decimal("4.00"),
            "Mexico": Decimal("5.70"),
        },
    },
    2025: {
        "role_col": 17,
        "geographies": {
            "India": {"standard": 18, "premium": 19},
            "US": {"standard": 20, "premium": 21},
            "Mexico": {"standard": 22, "premium": 23},
        },
        "escalation": {
            "India": Decimal("1.00"),
            "US": Decimal("1.00"),
            "Mexico": Decimal("1.00"),
        },
    },
}

GEOGRAPHY_MAPPING = {
    "India": "Offshore",
    "US": "Onshore",
    "Mexico": "Nearshore",
}


# --------------------------------------------------
# COMMON HELPERS
# --------------------------------------------------

def normalize_name(value):
    return " ".join(str(value).strip().casefold().split())


def parse_rate(value):
    if value is None:
        return None

    if isinstance(value, str):
        value = value.strip()

        if not value or value.lower() in ("n/a", "na", "-"):
            return None

    try:
        rate = Decimal(str(value)).quantize(Decimal("0.0001"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid rate value: {value}")

    if not rate.is_finite() or rate <= 0:
        raise ValueError(f"Rate must be positive: {value}")

    return rate


# --------------------------------------------------
# STEP 1: READ EXCEL WORKBOOK
# --------------------------------------------------

def parse_rate_card_workbook(file_path=None):
    print("parse....")
    path = Path(file_path) if file_path else EXCEL_FILE_PATH
    path = path.resolve()

    if not path.exists():
        raise FileNotFoundError(
            f"Rate card workbook not found: {path}"
        )

    workbook = load_workbook(
        filename=path,
        data_only=True,
        read_only=True,
    )

    try:
        if WORKSHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{WORKSHEET_NAME}' not found."
            )

        sheet = workbook[WORKSHEET_NAME]

        records = []
        warnings = []

        for section_name, section in SECTIONS.items():

            for year, year_config in YEAR_BLOCKS.items():

                role_col = year_config["role_col"]

                for row_number in range(
                    section["start_row"],
                    section["end_row"] + 1,
                ):

                    role_value = sheet.cell(
                        row=row_number,
                        column=role_col,
                    ).value

                    if not role_value:
                        continue

                    role_name = str(role_value).strip()

                    tiers = (
                        ["standard", "premium"]
                        if section["has_tiers"]
                        else ["standard"]
                    )

                    for geography, columns in (
                        year_config["geographies"].items()
                    ):

                        for tier_name in tiers:

                            raw_rate = sheet.cell(
                                row=row_number,
                                column=columns[tier_name],
                            ).value

                            try:
                                bill_rate = parse_rate(raw_rate)
                            except ValueError as exc:
                                warnings.append(
                                    f"{section_name}, {role_name}, "
                                    f"{geography}, {year}: {exc}"
                                )
                                continue

                            if bill_rate is None:
                                continue

                            records.append({
                                "business_section": section_name,
                                "role_name": role_name,
                                "geography": geography,
                                "application_geography": (
                                    GEOGRAPHY_MAPPING[geography]
                                ),
                                "tier_name": (
                                    tier_name.title()
                                    if section["has_tiers"]
                                    else None
                                ),
                                "year": year,
                                "bill_rate": bill_rate,
                                "currency": "USD",
                                "escalation_percentage": (
                                    year_config["escalation"].get(
                                        geography
                                    )
                                ),
                                "source_sheet": WORKSHEET_NAME,
                                "source_year": year,
                                "source_row": row_number,
                            })

        return {
            "records": records,
            "warnings": warnings,
            "total_records": len(records),
        }

    finally:
        workbook.close()


# --------------------------------------------------
# STEP 2: SYNCHRONIZE ROLES
# --------------------------------------------------

def sync_roles(db, records):

    existing_roles = db.query(Role).all()

    role_map = {}

    for role in existing_roles:
        key = normalize_name(role.role_name)

        if key in role_map:
            raise ValueError(
                f"Duplicate role names in database: {role.role_name}"
            )

        role_map[key] = role

    excel_roles = {
        normalize_name(record["role_name"]): record["role_name"]
        for record in records
    }

    inserted = 0
    updated = 0
    skipped = 0

    for key, role_name in excel_roles.items():

        existing = role_map.get(key)

        if existing is None:
            new_role = Role(
                role_name=role_name,
                status="ACTIVE",
            )
            db.add(new_role)
            role_map[key] = new_role
            inserted += 1

        elif (
            existing.role_name != role_name
            or existing.status != "ACTIVE"
        ):
            existing.role_name = role_name
            existing.status = "ACTIVE"
            updated += 1

        else:
            skipped += 1

    db.flush()

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "mapping": {
            key: role.id for key, role in role_map.items()
        },
    }


# --------------------------------------------------
# STEP 3: SYNCHRONIZE BUSINESS SECTIONS
# --------------------------------------------------

def sync_business_sections(db, records):

    existing_sections = db.query(BusinessSection).all()

    section_map = {}

    for section in existing_sections:
        key = normalize_name(section.section_name)

        if key in section_map:
            raise ValueError(
                f"Duplicate business section: {section.section_name}"
            )

        section_map[key] = section

    excel_sections = {
        normalize_name(record["business_section"]):
            record["business_section"]
        for record in records
    }

    inserted = 0
    updated = 0
    skipped = 0

    for key, section_name in excel_sections.items():

        supports_tiers = SECTIONS[section_name]["has_tiers"]

        existing = section_map.get(key)

        if existing is None:

            new_section = BusinessSection(
                section_name=section_name,
                supports_tiers=supports_tiers,
                status="ACTIVE",
            )

            db.add(new_section)
            section_map[key] = new_section
            inserted += 1

        elif (
            existing.section_name != section_name
            or existing.supports_tiers != supports_tiers
            or existing.status != "ACTIVE"
        ):

            existing.section_name = section_name
            existing.supports_tiers = supports_tiers
            existing.status = "ACTIVE"
            updated += 1

        else:
            skipped += 1

    db.flush()

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "mapping": {
            key: section.id for key, section in section_map.items()
        },
    }


# --------------------------------------------------
# STEP 4: SYNCHRONIZE RATE CARDS
# --------------------------------------------------

def sync_rate_cards(db, records, role_map, section_map):

    geographies = {
        normalize_name(item.geo_name): item.id
        for item in db.query(GeoLocation).all()
    }

    tiers = {
        normalize_name(item.tier_name): item.id
        for item in db.query(Tier).all()
    }

    existing_cards = db.query(RateCard).all()

    rate_card_map = {}

    for card in existing_cards:
        key = (
            card.business_section_id,
            card.role_id,
            card.geo_location_id,
            card.tier_key,
            card.year,
        )

        if key in rate_card_map:
            raise ValueError(f"Duplicate rate-card key: {key}")

        rate_card_map[key] = card

    inserted = 0
    updated = 0
    skipped = 0
    input_keys = set()

    for record in records:

        section_key = normalize_name(record["business_section"])
        role_key = normalize_name(record["role_name"])
        geo_key = normalize_name(record["application_geography"])

        if section_key not in section_map:
            raise ValueError(
                f"Business section not found: {record['business_section']}"
            )

        if role_key not in role_map:
            raise ValueError(
                f"Role not found: {record['role_name']}"
            )

        if geo_key not in geographies:
            raise ValueError(
                f"Geography not found: {record['application_geography']}"
            )

        section_id = section_map[section_key]
        role_id = role_map[role_key]
        geo_id = geographies[geo_key]

        if record["tier_name"]:
            tier_key_name = normalize_name(record["tier_name"])

            if tier_key_name not in tiers:
                raise ValueError(
                    f"Tier not found: {record['tier_name']}"
                )

            tier_id = tiers[tier_key_name]
            tier_key = f"TIER:{tier_id}"

        else:
            tier_id = None
            tier_key = "NA"

        key = (
            section_id,
            role_id,
            geo_id,
            tier_key,
            record["year"],
        )

        if key in input_keys:
            raise ValueError(
                f"Duplicate Excel rate-card combination: {key}"
            )

        input_keys.add(key)

        bill_rate = record["bill_rate"]
        currency = record["currency"]

        existing = rate_card_map.get(key)

        if existing is None:

            new_card = RateCard(
                business_section_id=section_id,
                role_id=role_id,
                geo_location_id=geo_id,
                tier_id=tier_id,
                tier_key=tier_key,
                year=record["year"],
                bill_rate=bill_rate,
                currency=currency,
                escalation_percentage=(
                    record["escalation_percentage"]
                ),
                source_sheet=record["source_sheet"],
                source_year=record["source_year"],
            )

            db.add(new_card)
            rate_card_map[key] = new_card
            inserted += 1

        else:

            changed = (
                existing.bill_rate != bill_rate
                or existing.currency != currency
                or existing.tier_id != tier_id
                or existing.escalation_percentage
                != record["escalation_percentage"]
                or existing.source_sheet != record["source_sheet"]
                or existing.source_year != record["source_year"]
            )

            if changed:
                existing.bill_rate = bill_rate
                existing.currency = currency
                existing.tier_id = tier_id
                existing.escalation_percentage = (
                    record["escalation_percentage"]
                )
                existing.source_sheet = record["source_sheet"]
                existing.source_year = record["source_year"]

                updated += 1

            else:
                skipped += 1

    db.flush()

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
    }


# --------------------------------------------------
# STEP 5: MAIN IMPORT FUNCTION
# --------------------------------------------------

def import_accenture_rate_card_to_database(db):

    try:
        print("Reading Accenture Excel workbook...")

        parsed = parse_rate_card_workbook()

        records = parsed["records"]

        if not records:
            raise ValueError(
                "No valid rate-card records found in Excel."
            )

        print("Excel records:", len(records))

        print("\nSynchronizing roles...")

        role_result = sync_roles(db, records)

        print("Synchronizing business sections...")

        section_result = sync_business_sections(db, records)

        print("Synchronizing rate cards...")

        rate_result = sync_rate_cards(
            db,
            records,
            role_result["mapping"],
            section_result["mapping"],
        )

        db.commit()

        return {
            "success": True,
            "total_records": parsed["total_records"],
            "warnings": parsed["warnings"],
            "inserted_roles": role_result["inserted"],
            "updated_roles": role_result["updated"],
            "skipped_roles": role_result["skipped"],
            "inserted_business_sections": section_result["inserted"],
            "updated_business_sections": section_result["updated"],
            "skipped_business_sections": section_result["skipped"],
            "inserted_count": rate_result["inserted"],
            "updated_count": rate_result["updated"],
            "skipped_count": rate_result["skipped"],
            "message": "Accenture rate-card synchronization completed.",
        }

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# STEP 6: RUN SCRIPT DIRECTLY
# --------------------------------------------------

if __name__ == "__main__":

    db = SessionLocal()

    try:
        print("\nStarting Accenture Rate Card Synchronization...\n")

        result = import_accenture_rate_card_to_database(db)

        print("\n========== IMPORT SUMMARY ==========")

        for key, value in result.items():
            print(f"{key}: {value}")

        print("\nImport completed successfully.")

    except Exception as exc:
        print("\nIMPORT FAILED:", exc)

    finally:
        db.close()