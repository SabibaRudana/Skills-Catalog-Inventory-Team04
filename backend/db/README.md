# Database

PostgreSQL schema for the Skills Catalog & Inventory

| File | What it is |
|---|---|
| `../schema.sql` | Every table, rule and view. Safe to run again at any time: it only adds what is missing and never deletes data. |
| `../scripts/seed_from_xlsx.py` | Loads the sponsor's spreadsheet. `--sample` adds about 2,000 sample skill records (the same ones every run). |
| `queries.sql` | Ready-made SQL for the features not built yet, one query per DAO method in the class diagrams, in `:name` style for SQLAlchemy `text()`. |
| `db_tests.sql` | 26 database rule tests (DB-01 to DB-26 in the Test Plan). Run with `python -m pytest` or `psql -d workforce_planner -f db/db_tests.sql`. Rolled back, so they never change data. |

## Tables

Names and status words follow the sponsor's spreadsheet.

| Area | Table | Notes |
|---|---|---|
| Organization | `organization`, `person` | As in the spreadsheet. `is_admin` is 0 or 1. Manager 0 in the spreadsheet is stored as NULL (top of the org chart). |
| Catalog | `skill_type` | The 4 sponsor types. A table so Workforce Planners can add or rename types (WP-05); renaming updates every skill. |
| | `skill` | `status` is `'Approved'` or `'Canceled'`. Added: `description` (WP-02/03). Names are unique ignoring capitals. |
| | `proficiency_level` | Levels per skill (WP-07). Every skill gets Beginner (1), Intermediate (2), Expert (3) automatically. |
| Inventory | `person_skill` | One row per person and skill. `status` is `'Requested'`, `'Approved'` or `'Canceled'`. Added: `person_skill_id` (the request id for RM-06 to RM-08), `proficiency`, `requested_by`, `requested_date`, `employee_note`, `reviewed_by`, `reviewed_date`, `review_note`. |
| Projects | `project`, `project_skill_required`, `person_project_assignment` | Organizational Leader use cases. Loaded from the spreadsheet. |
| Imports | `import_job`, `rejected_row` | Business Operations import log (BO-01 to BO-03). |

All new columns have defaults or allow NULL, so code that does not know about them keeps working.

## Rules the database enforces

Catch these in the service layer and turn them into a message. In SQLAlchemy the code is `err.orig.sqlstate`.

| Rule | Use cases | Error code |
|---|---|---|
| Skill names unique, ignoring capitals | WP-03 | 23505 |
| A person cannot have the same skill twice | RM-03, GU-03 | 23505 |
| A skill canceled in the catalog cannot be newly given, approved, or brought back; people who already have it keep it | WP-04, RM-03, RM-05, RM-07 | 23514 |
| Cannot delete a skill type that skills use | WP-05 | 23503 |
| Cannot remove a proficiency level someone holds; proficiency must be a defined level | WP-07, RM-05 | 23503 |
| Unknown person or skill | all | 23503 |
| Invalid status value, person as own manager, project ending before it starts | all | 23514 |
| Decisions get a `reviewed_date` automatically; re-requesting a canceled skill clears the old review | RM-07, RM-08, GU-03 | (automatic) |

Never delete `person_skill` rows: set them to `'Canceled'` (RM-04, RM-08) so history is kept.

## Views

| View | Use for |
|---|---|
| `v_person_roles` | GU-01: which roles a person has. Resource Manager = has direct reports; Organizational Leader = manages an organization; Workforce Planner and Business Operations = `is_admin = 1`. |
| `v_skill_catalog` | WP-01: skills with the number of Approved holders. |
| `v_person_skill_detail` | `person_skill` with names, levels and the skill's catalog status filled in (RM-02, RM-06, GU-06). |
| `v_team_summary` | RM-01: a manager's direct reports with approved and pending counts. |

## Test people (with `--sample` data)

| Person | Use as |
|---|---|
| 8 Brantley Whitney | Resource Manager: 7 direct reports, 3 pending requests |
| 1 Kamryn Villa | General User: C++ and Product Feature Design Approved, QA Testing Canceled |
| 7 Alani Sandoval | General User with 2 pending requests |
| 979 Monica Sullivan | Admin (Workforce Planner and Business Operations) |
| 110 Mylo Hobbs | Organizational Leader of Distribution Engineering |
| 94 Bruce Knox | Holds ECCP, a skill canceled in the catalog |

## Open questions for the sponsor

1. Should Workforce Planner and Business Operations come from `is_admin`, or from organization membership (for example org 7, Workforce Planning)?
2. Does the sponsor have real person-skill sample rows to use instead of the generated ones?
