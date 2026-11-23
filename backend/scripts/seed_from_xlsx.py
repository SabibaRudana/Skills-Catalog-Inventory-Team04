"""Loads the Organization, Person and Skill sheets from the sponsor's
spreadsheet into PostgreSQL. Safe to run more than once: existing rows are
updated instead of duplicated.

Usage:
    python scripts/seed_from_xlsx.py path/to/data.xlsx [--demo]
"""

import argparse
import sys
from pathlib import Path

# Lets this script import "app" when run directly as a file, since its own
# folder (not the backend root) is what Python puts on sys.path by default.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openpyxl
from sqlalchemy import text

from app.database import engine

# A few sample person_skill rows, since the spreadsheet has none. Only used
# with --demo.
DEMO_PERSON_SKILLS = [
    (1, 1, "Approved"),
    (2, 1, "Approved"),
    (3, 1, "Requested"),
    (1, 4, "Approved"),
]


def seed_organizations(conn, sheet):
    """First pass: create each organization with no manager yet, since the
    manager is a person and people are not loaded until the next step."""
    for organization_id, organization_name, _manager_person_id in sheet.iter_rows(min_row=2, values_only=True):
        conn.execute(
            text("""
                INSERT INTO organization (organization_id, organization_name, organization_manager_person_id)
                VALUES (:id, :name, NULL)
                ON CONFLICT (organization_id) DO UPDATE
                SET organization_name = EXCLUDED.organization_name
            """),
            {"id": organization_id, "name": organization_name},
        )


def seed_people(conn, sheet):
    rows = list(sheet.iter_rows(min_row=2, values_only=True))

    # First pass: create every person with no manager yet, so that a
    # person's manager (loaded in the second pass below) is guaranteed to
    # already exist.
    for person_id, person_name, _manager_person_id, organization_id, is_admin in rows:
        conn.execute(
            text("""
                INSERT INTO person (person_id, person_name, manager_person_id, organization_id, is_admin)
                VALUES (:id, :name, NULL, :org_id, :is_admin)
                ON CONFLICT (person_id) DO UPDATE
                SET person_name = EXCLUDED.person_name,
                    organization_id = EXCLUDED.organization_id,
                    is_admin = EXCLUDED.is_admin
            """),
            {"id": person_id, "name": person_name, "org_id": organization_id, "is_admin": is_admin},
        )

    # Second pass: fill in each person's manager. Manager Person Id 0 is not
    # a real person, so it is stored as NULL.
    for person_id, person_name, manager_person_id, organization_id, is_admin in rows:
        clean_manager_id = None if manager_person_id in (0, None) else manager_person_id
        conn.execute(
            text("UPDATE person SET manager_person_id = :manager_id WHERE person_id = :id"),
            {"manager_id": clean_manager_id, "id": person_id},
        )


def seed_organization_managers(conn, sheet):
    """Now that every person exists, fill in each organization's manager."""
    for organization_id, _organization_name, manager_person_id in sheet.iter_rows(min_row=2, values_only=True):
        conn.execute(
            text("UPDATE organization SET organization_manager_person_id = :manager_id WHERE organization_id = :id"),
            {"manager_id": manager_person_id, "id": organization_id},
        )


def seed_skills(conn, sheet):
    for skill_id, skill_name, status, skill_type in sheet.iter_rows(min_row=2, values_only=True):
        conn.execute(
            text("""
                INSERT INTO skill (skill_id, skill_name, status, skill_type)
                VALUES (:id, :name, :status, :type)
                ON CONFLICT (skill_id) DO UPDATE
                SET skill_name = EXCLUDED.skill_name,
                    status = EXCLUDED.status,
                    skill_type = EXCLUDED.skill_type
            """),
            {"id": skill_id, "name": skill_name, "status": status, "type": skill_type},
        )

    # New skills added through the API get their id from this sequence, so
    # push it past the highest id we just seeded by hand.
    conn.execute(text("SELECT setval('skill_skill_id_seq', (SELECT MAX(skill_id) FROM skill))"))


def seed_demo_person_skills(conn):
    for person_id, skill_id, status in DEMO_PERSON_SKILLS:
        conn.execute(
            text("""
                INSERT INTO person_skill (person_id, skill_id, status)
                VALUES (:person_id, :skill_id, :status)
                ON CONFLICT (person_id, skill_id) DO UPDATE SET status = EXCLUDED.status
            """),
            {"person_id": person_id, "skill_id": skill_id, "status": status},
        )


def main():
    parser = argparse.ArgumentParser(description="Seed the database from the sponsor's spreadsheet.")
    parser.add_argument("xlsx_path", help="Path to the .xlsx file")
    parser.add_argument("--demo", action="store_true", help="Also add a few sample person_skill rows")
    args = parser.parse_args()

    if engine is None:
        print("DATABASE_URL is not set. Copy .env.example to .env and fill it in.", file=sys.stderr)
        sys.exit(1)

    workbook = openpyxl.load_workbook(args.xlsx_path, data_only=True)

    with engine.begin() as conn:
        seed_organizations(conn, workbook["Organization DATA"])
        seed_people(conn, workbook["Person DATA"])
        seed_organization_managers(conn, workbook["Organization DATA"])
        seed_skills(conn, workbook["Skill DATA"])
        if args.demo:
            seed_demo_person_skills(conn)

    print("Seed complete.")


if __name__ == "__main__":
    main()
