# Skills Catalog & Inventory

SE4485 Group 4 project for Sabre Corporation. A web app that keeps a skills catalog and shows which people have which skills.

## What is built

| Part | Pages | Who uses it |
|---|---|---|
| Sign in | `login.html` | Everyone |
| Workforce Planner | `index.html`, `add.html`, `edit.html` | Admins |
| General User | `my-skills.html`, `browse.html` | Everyone |
| Business Operations | `import-export.html` | Admins |
| Resource Manager | `team.html`, `team-member.html`, `pending.html`, `find.html` | Anyone with direct reports |
| Organizational Leader | `org-skills.html`, `org-people.html` | Everyone |

Resource Manager covers RM-01 to RM-10: My team, a team member's profile (add, remove, bring back, change proficiency), pending requests (approve, reject with a note, bulk), and find by skill. Try it as Brantley Whitney (7 direct reports, 3 pending requests). If you signed in before this update, sign out and back in so the Resource Manager link appears.

## Run it

PostgreSQL must be installed and running first.

**Mac and Linux**
```bash
./setup.sh   # once
./run.sh     # every time
```

**Windows (PowerShell)** (not tested on Windows yet, tell the group if a step fails)

1. Install Python 3.12 or newer from python.org (tick "Add Python to PATH").
2. Install PostgreSQL from postgresql.org and remember the `postgres` password.
3. Close and reopen PowerShell, then run:
```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
createdb -U postgres workforce_planner
psql -U postgres -d workforce_planner -f schema.sql
copy .env.example .env
```
4. Open `.env` and set `DATABASE_URL=postgresql+psycopg://postgres:YOURPASSWORD@localhost:5432/workforce_planner`
5. Then run:
```powershell
python scripts\seed_from_xlsx.py "..\sample data\<spreadsheet name>.xlsx" --sample
uvicorn app.main:app --reload
```
To start again later: `cd backend`, `.venv\Scripts\Activate.ps1`, `uvicorn app.main:app --reload`.

If something goes wrong:
- "running scripts is disabled": run `Set-ExecutionPolicy -Scope Process Bypass` and try again.
- "createdb is not recognized": add `C:\Program Files\PostgreSQL\16\bin` to PATH and reopen PowerShell.
- "password authentication failed": the password in `.env` is wrong.

**Then open** http://127.0.0.1:8000. All API endpoints are listed and testable at http://127.0.0.1:8000/docs.

## Try it: who to sign in as

The sign in page lists the sponsor's 988 people. Type part of a name in "Find your name".

| Sign in as | You can use |
|---|---|
| An admin: Monica Sullivan, Evan Castillo, Eva McPherson, Foster Avila, Amiyah Wu, Kyson Salinas or Nicole McLean | Workforce Planner, Business Operations, Organizational Leader and General User |
| A manager, for example Brantley Whitney | Resource Manager, Organizational Leader and General User |
| Anyone else, for example Kamryn Villa | Organizational Leader and General User |

There are no passwords. Anyone can pick any name. This is a temporary stand-in for the demo, not real security.

## Run the tests

```bash
cd backend
source .venv/bin/activate    # Windows: .venv\Scripts\Activate.ps1
python -m pytest
```

This also runs the 26 database rule tests (`tests/test_database_rules.py`) when `.env` points at your database. They never change your data. Without a database they are skipped.

## Already ran setup before the database update?

Pull the latest code, then run `./setup.sh` again. `schema.sql` only adds the new tables and columns and keeps all your data. The Windows equivalent is `psql -U postgres -d workforce_planner -f schema.sql`, then the seed command above.

## Business Operations

One page, `import-export.html`: upload a CSV or Excel file of skills or resource skills, see what was added/skipped/rejected and why, or download the catalog or inventory as a CSV. Sign in as an admin, for example Monica Sullivan.

Two sample files in `backend/sample_files/` to try it with:
- `skills-sample.csv` — a few new skills, one with a bad type, one duplicate name within the file, one skill already in the catalog (Java), and one empty name.
- `resource-skills-sample.csv` — real people (Kamryn Villa, Clay Li, Paige Santiago) with real skills, plus an unknown person, an unknown skill and a duplicate pair.

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `POST /api/imports/skills` (multipart field `file`) | Import skills | 200 | 422 `UNSUPPORTED_FILE`, 422 `MISSING_COLUMN` |
| `POST /api/imports/resource-skills` (multipart field `file`) | Import resource skills | 200 | 422 `UNSUPPORTED_FILE`, 422 `MISSING_COLUMN` |
| `GET /api/exports/skills-catalog?status=` | Download the catalog as CSV | 200 (`text/csv`) | 422 `INVALID_STATUS` |
| `GET /api/exports/skills-inventory?status=` | Download the inventory as CSV | 200 (`text/csv`) | 422 `INVALID_STATUS` |

## Organizational Leader

Two pages: `org-skills.html` lists the approved skills held in your own organization, most people first, with a coverage bar; click "View people" (on `org-people.html`) to see who in your organization has that skill approved. Sign in as any person and open "Organizational Leader" in the header — everyone sees their own organization, there is no separate leader role in the sponsor data. Only Approved catalog skills and Approved person skills are counted.

If a person's skills list looks empty, use the Resource Manager or Business Operations pages first to approve some skills for people in that organization, or try a different person.

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `GET /api/leaders/{personId}/skills` | Approved skills in the person's organization, most people first | 200 | 404 unknown person |
| `GET /api/leaders/{personId}/skills/{skillId}/people` | People in the organization with that skill approved | 200 | 404 unknown person, 404 skill not found or canceled |

## Add your own part

1. Copy the folder `backend/app/catalog/` and rename it. It has `models.py`, `dao.py`, `service.py`, `controller.py` and `schemas.py`.
2. Check `backend/db/queries.sql` first: it has ready SQL for the Resource Manager, Organizational Leader, Business Operations and other remaining use cases. Add any new tables to `backend/schema.sql` (see `backend/db/README.md`).
3. In `backend/app/main.py`, add your router with `app.include_router(...)`. Register your own error types the same way the existing ones are.
4. Put your pages in `frontend/` and call `requireSignIn()` from `session.js` at the top of each page.
5. Write unit tests in `backend/tests/` using your in-memory DAO, so they do not need PostgreSQL.

## Data

The database is described in `backend/db/README.md`: every table, the rules the database enforces on its own, and the error codes to catch.

The sponsor's spreadsheet in `sample data/` is the source of truth for tables and allowed values. If anything here disagrees with it, the spreadsheet wins.

## Deploy to Google Cloud

Runs on Cloud Run (app), Cloud SQL for PostgreSQL (database) and Cloud Storage (seed file plus an archive of every import upload and export download). All scripts are in `deploy/`; settings are in `deploy/config.sh` (project `skills-catalog-and-inventory`, region `us-central1`). Expect roughly $10 to $15 a month, almost all of it Cloud SQL.

There are two ways to deploy. Both build the same thing. **Pick one per project and stick with it**; do not mix them.

| | Shell scripts | Terraform (Infrastructure Manager) |
|---|---|---|
| Create / update | `./deploy/provision.sh` once, then `./deploy/deploy.sh` each release | `./deploy/infra-manager.sh up` (first time and each release) |
| Delete | `./deploy/teardown.sh` | `./deploy/infra-manager.sh down` |
| Budget alert | Created by `provision.sh` | Not included; add one in Console > Billing > Budgets |

Before either one, install the [gcloud CLI](https://cloud.google.com/sdk/docs/install), run `gcloud auth login`, and make sure the project has billing linked.

**Shell scripts**
```bash
./deploy/provision.sh    # once: APIs, database, bucket, secret, service account, budget alert
INVOKERS="user:you@gmail.com user:teammate@gmail.com" ./deploy/deploy.sh   # every release
```

**Terraform with Infrastructure Manager** (details in `deploy/terraform/README.md`)
```bash
INVOKERS="user:you@gmail.com user:teammate@gmail.com" ./deploy/infra-manager.sh up   # first time and every release
```
On the first run, this sets up an `infra-manager` service account that runs Terraform. It then creates the infrastructure using a placeholder image, uploads the seed spreadsheet, builds the real image, re-applies with that image and runs the schema and seed job. The first run takes about 15 minutes, mostly creating Cloud SQL.

Works the same for both:
- **Access is private.** The sign in page has no passwords, so the service does not allow public access. Only the Google accounts in `INVOKERS` can reach it. Removing someone from `INVOKERS` only takes away their access with the Terraform path. With the shell scripts, remove them in the Cloud Run console (Security tab). To open the app from your machine, run `gcloud run services proxy skills-catalog --region us-central1 --port 8080`, then visit http://127.0.0.1:8080.
- **Re-seed or re-apply the schema:** every release runs the `skills-db-init` job, which is safe to repeat. To run it on its own: `gcloud run jobs execute skills-db-init --region us-central1 --wait`.
- **Archive:** uploads and exports are copied to `gs://<project>-data/archive/...`. Local runs skip this (it only turns on when `ARCHIVE_BUCKET` is set).
- **Save credits:** `./deploy/pause.sh` stops the database between demos and `./deploy/resume.sh` starts it again. With Terraform, the next `infra-manager.sh up` also starts it again.
