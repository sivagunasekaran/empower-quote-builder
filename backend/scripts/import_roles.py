from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.models.role.role import Role


def import_roles_from_excel(
    db: Session,
    excel_path: str,
    sheet_name=0,
) -> dict:
    """
    Import unique roles from Excel into the roles table.

    Expected Excel column: role_name
    New records receive status ACTIVE.
    Existing roles are skipped.
    """

    file_path = Path(excel_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Excel file not found: {file_path}")

    # Read Excel
    df = pd.read_excel(file_path, sheet_name=sheet_name)

    # Normalize column headers
    df.columns = df.columns.astype(str).str.strip()

    if "role_name" not in df.columns:
        raise ValueError(
            f"'role_name' column not found. Available columns: {list(df.columns)}"
        )

    # Extract and clean role names
    role_names = (
        df["role_name"]
        .dropna()
        .astype(str)
        .str.strip()
    )

    role_names = {
        name for name in role_names
        if name and name.lower() != "nan"
    }

    # Load existing roles
    existing_roles = db.query(Role.role_name).all()

    existing_names = {
        row[0].strip().lower()
        for row in existing_roles
        if row[0]
    }

    inserted_count = 0
    skipped_count = 0

    try:
        for role_name in sorted(role_names):

            if role_name.lower() in existing_names:
                skipped_count += 1
                continue

            role = Role(
                role_name=role_name,
                status="ACTIVE",
            )

            db.add(role)
            inserted_count += 1

        db.commit()

        return {
            "inserted": inserted_count,
            "skipped": skipped_count,
            "total_excel_roles": len(role_names),
        }

    except Exception:
        db.rollback()
        raise


if __name__ == "__main__":

    EXCEL_PATH = (
        r"C:\Users\siva.gunasekaran\OneDrive - Accenture\Desktop"
        r"\empower-quote-builder\backend\Dummy-Accenture Rate Card 2025.xlsx"
    )

    db = SessionLocal()

    try:
        result = import_roles_from_excel(
            db=db,
            excel_path=EXCEL_PATH,
            sheet_name=0,
        )

        print("Role import completed!")
        print(f"Total roles: {result['total_excel_roles']}")
        print(f"Inserted: {result['inserted']}")
        print(f"Skipped: {result['skipped']}")

    finally:
        db.close()