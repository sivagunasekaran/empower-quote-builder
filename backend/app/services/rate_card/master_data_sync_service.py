
from sqlalchemy.orm import Session

from app.models.role.role import Role
from app.models.business_section.business_section import BusinessSection


def normalize_name(value: str) -> str:
    return " ".join(value.strip().casefold().split())


# =====================================================
# BUSINESS SECTION SYNCHRONIZATION
# =====================================================

def preview_missing_business_sections(
    db: Session,
    records: list[dict],
) -> list[str]:

    existing_sections = db.query(BusinessSection).all()

    existing_names = {
        normalize_name(section.section_name)
        for section in existing_sections
    }

    excel_sections = {
        record["business_section"].strip()
        for record in records
    }

    missing_sections = sorted(
        section_name
        for section_name in excel_sections
        if normalize_name(section_name) not in existing_names
    )

    return missing_sections


def create_missing_business_sections(
    db: Session,
    records: list[dict],
) -> int:
    """
    Create missing business sections.

    Existing sections are not modified.
    """

    missing_sections = preview_missing_business_sections(
        db, records
    )

    if not missing_sections:
        return 0

    try:
        section_tier_mapping = {}

        for record in records:
            section_name = record["business_section"]

            has_tiers = record.get("tier_name") is not None

            section_tier_mapping[normalize_name(section_name)] = (
                section_tier_mapping.get(
                    normalize_name(section_name), False
                ) or has_tiers
            )

        inserted_count = 0

        for section_name in missing_sections:
            db.add(
                BusinessSection(
                    section_name=section_name,
                    supports_tiers=section_tier_mapping[
                        normalize_name(section_name)
                    ],
                    status="ACTIVE",
                )
            )

            inserted_count += 1

        db.flush()

        return inserted_count

    except Exception:
        db.rollback()
        raise


# =====================================================
# ROLE SYNCHRONIZATION
# =====================================================

def preview_missing_roles(
    db: Session,
    records: list[dict],
) -> list[str]:

    existing_roles = db.query(Role).all()

    existing_names = {
        normalize_name(role.role_name)
        for role in existing_roles
    }

    excel_roles = {
        record["role_name"].strip()
        for record in records
    }

    missing_roles = sorted(
        role_name
        for role_name in excel_roles
        if normalize_name(role_name) not in existing_names
    )

    return missing_roles


def create_missing_roles(
    db: Session,
    missing_roles: list[str],
) -> int:
    """
    Insert missing roles.

    Existing role records are never modified.
    """

    if not missing_roles:
        return 0

    try:
        existing_roles = db.query(Role).all()

        existing_names = {
            normalize_name(role.role_name)
            for role in existing_roles
        }

        inserted_count = 0

        for role_name in missing_roles:
            normalized = normalize_name(role_name)

            if normalized in existing_names:
                continue

            db.add(
                Role(
                    role_name=role_name,
                    status="ACTIVE",
                )
            )

            existing_names.add(normalized)
            inserted_count += 1

        db.flush()

        return inserted_count

    except Exception:
        db.rollback()
        raise
