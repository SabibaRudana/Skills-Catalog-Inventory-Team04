"""Loads the Organization, Person, Skill, Project and Project Skill Required
sheets from the sponsor's spreadsheet into PostgreSQL. Safe to run more than
once: existing rows are updated instead of duplicated.

Usage:
    python scripts/seed_from_xlsx.py path/to/data.xlsx [--demo | --sample]

    --demo    adds 4 sample person_skill rows
    --sample  adds about 2,000 sample person_skill rows (same rows every run)
"""

import argparse
import random
import sys
from datetime import datetime, timedelta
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


def seed_projects(conn, project_sheet, project_skill_sheet):
    for row in project_sheet.iter_rows(min_row=2, values_only=True):
        project_id, project_name, status, organization_id, start_date, end_date = row[:6]
        if project_id is None:
            continue
        conn.execute(
            text("""
                INSERT INTO project (project_id, project_name, status, project_owning_organization_id,
                                     project_start_date, project_end_date)
                VALUES (:id, :name, :status, :org_id, :start_date, :end_date)
                ON CONFLICT (project_id) DO UPDATE
                SET project_name = EXCLUDED.project_name,
                    status = EXCLUDED.status,
                    project_owning_organization_id = EXCLUDED.project_owning_organization_id,
                    project_start_date = EXCLUDED.project_start_date,
                    project_end_date = EXCLUDED.project_end_date
            """),
            {"id": project_id, "name": project_name, "status": status, "org_id": organization_id,
             "start_date": start_date, "end_date": end_date},
        )
    conn.execute(text("SELECT setval('project_project_id_seq', (SELECT MAX(project_id) FROM project))"))

    for row in project_skill_sheet.iter_rows(min_row=2, values_only=True):
        project_id, skill_id, status = row[:3]
        if project_id is None:
            continue
        conn.execute(
            text("""
                INSERT INTO project_skill_required (project_id, skill_id, status)
                VALUES (:project_id, :skill_id, :status)
                ON CONFLICT (project_id, skill_id) DO UPDATE SET status = EXCLUDED.status
            """),
            {"project_id": project_id, "skill_id": skill_id, "status": status},
        )


def seed_sample_person_skills(conn, person_sheet, skill_sheet):
    """Adds about 2,000 sample person_skill rows. Same rows every run."""
    people = [r for r in person_sheet.iter_rows(min_row=2, values_only=True) if r[0] is not None]
    skills = [r for r in skill_sheet.iter_rows(min_row=2, values_only=True) if r[0] is not None]

    rnd = random.Random(4485)
    manager_of = {int(p[0]): (int(p[2]) if p[2] not in (None, 0) else None) for p in people}
    admin_id = next(int(p[0]) for p in people if p[4] == 1)
    skill_ids = [int(s[0]) for s in skills]
    canceled_skills = {int(s[0]) for s in skills if str(s[2]).lower() == "canceled"}
    base = datetime(2026, 9, 1, 9, 0)

    rows = []
    for person_id in sorted(manager_of):
        how_many = rnd.choices([0, 1, 2, 3, 4], weights=[10, 20, 30, 25, 15])[0]
        for skill_id in rnd.sample(skill_ids, how_many):
            if skill_id in canceled_skills and rnd.random() < 0.85:
                continue  # keep only a few
            status = rnd.choices(["Approved", "Requested", "Canceled"], weights=[72, 18, 10])[0]
            if skill_id in canceled_skills and status == "Requested":
                status = "Approved"
            reviewer = manager_of[person_id] or admin_id
            direct_assign = status == "Approved" and rnd.random() < 0.3  # added by manager
            requested_by = reviewer if direct_assign else person_id
            requested_date = base + timedelta(days=rnd.randint(0, 70), minutes=rnd.randint(0, 600))
            proficiency = rnd.choices([1, 2, 3], weights=[35, 40, 25])[0]
            employee_note = (rnd.choice(["Used this on my last project.", "Completed internal training.",
                                         "Certified this year.", None]) if requested_by == person_id else None)
            if status == "Requested":
                reviewed_by = reviewed_date = review_note = None
            else:
                reviewed_by = reviewer
                reviewed_date = requested_date + timedelta(days=rnd.randint(0, 5) if not direct_assign else 0)
                review_note = (rnd.choice(["Not enough evidence yet.", "Duplicate of another skill.", None])
                               if status == "Canceled" else None)
            rows.append({
                "person_id": person_id, "skill_id": skill_id, "proficiency": proficiency, "status": status,
                "requested_by": requested_by, "requested_date": requested_date, "employee_note": employee_note,
                "reviewed_by": reviewed_by, "reviewed_date": reviewed_date, "review_note": review_note,
            })

    # Pause the canceled-skill rule while adding these rows.
    conn.execute(text("ALTER TABLE person_skill DISABLE TRIGGER person_skill_canceled_skill_check"))
    conn.execute(
        text("""
            INSERT INTO person_skill (person_id, skill_id, proficiency, status, requested_by, requested_date,
                                      employee_note, reviewed_by, reviewed_date, review_note)
            VALUES (:person_id, :skill_id, :proficiency, :status, :requested_by, :requested_date,
                    :employee_note, :reviewed_by, :reviewed_date, :review_note)
            ON CONFLICT (person_id, skill_id) DO NOTHING
        """),
        rows,
    )
    conn.execute(text("ALTER TABLE person_skill ENABLE TRIGGER person_skill_canceled_skill_check"))
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description="Seed the database from the sponsor's spreadsheet.")
    parser.add_argument("xlsx_path", help="Path to the .xlsx file")
    parser.add_argument("--demo", action="store_true", help="Also add a few sample person_skill rows")
    parser.add_argument("--sample", action="store_true",
                        help="Also add about 2,000 sample person_skill rows (use instead of --demo)")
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
        seed_projects(conn, workbook["Project DATA"], workbook["Project Skill Required DATA"])
        if args.sample:
            count = seed_sample_person_skills(conn, workbook["Person DATA"], workbook["Skill DATA"])
            print(f"Added up to {count} sample person_skill rows.")
        elif args.demo:
            seed_demo_person_skills(conn)

    print("Seed complete.")


if __name__ == "__main__":
    main()
