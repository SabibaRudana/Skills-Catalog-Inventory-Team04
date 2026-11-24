# Skills Catalog & Inventory

SE4485 Group 4 project for Sabre Corporation. A web app that keeps a skills catalog and shows which people have which skills.

## What is built

| Part | Pages | Who uses it |
|---|---|---|
| Sign in | `login.html` | Everyone |
| Workforce Planner | `index.html`, `add.html`, `edit.html` | Admins |
| General User | `my-skills.html`, `browse.html` | Everyone |
| Resource Manager | `team.html`, `team-member.html`, `pending.html`, `find.html` | Anyone with direct reports |

Not built yet: Organizational Leader, Business Operations.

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
python scripts\seed_from_xlsx.py "..\sample data\<spreadsheet name>.xlsx" --demo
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
| An admin: Monica Sullivan, Evan Castillo, Eva McPherson, Foster Avila, Amiyah Wu, Kyson Salinas or Nicole McLean | Workforce Planner and General User |
| Brantley Whitney (manages Kamryn Villa, Clay Li, Paige Santiago, Beckham Hubbard, Rosie Long, Jace Delgado and Alani Sandoval) | Resource Manager and General User |
| Anyone else, for example Kamryn Villa | General User only |

There are no passwords. Anyone can pick any name. This is a temporary stand-in for the demo, not real security.

## Run the tests

```bash
cd backend
source .venv/bin/activate    # Windows: .venv\Scripts\Activate.ps1
python -m pytest
```

## Resource Manager

Three tabs share a tab bar (`rm-tabs.js`): `team.html` (your direct reports, with approved/pending counts), `pending.html` (approve or reject requests from your team) and `find.html` (see who on your team has a given skill approved). `team-member.html` (one person's skills — add, remove, bring back) is reached from a "View profile" link and highlights the "My team" tab.

Sign in as Brantley Whitney to try it — he has 7 direct reports (see the table above). To see Pending requests do something, first create some Requested skills, either with `--demo` when seeding or by signing in as one of his reports in General User and requesting a skill there.

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `GET /api/managers/{managerId}/team?search=` | Your direct reports, with approved/pending counts | 200 | 404 |
| `GET /api/managers/{managerId}/team/{personId}/skills` | One direct report's skills | 200 | 403, 404 |
| `GET /api/managers/{managerId}/team/{personId}/assignable-skills` | Approved skills they don't already have | 200 | 403, 404 |
| `POST /api/managers/{managerId}/team/{personId}/skills` body `{"skillId": 1}` | Add a skill, approved right away | 201 | 403, 404, 409 `ALREADY_APPROVED` |
| `PUT /api/managers/{managerId}/team/{personId}/skills/{skillId}` body `{"status": "Approved"}` | Approve, reject, remove or bring back | 200 | 403 `NOT_DIRECT_REPORT`, 404, 409 `INVALID_CHANGE`, 422 |
| `GET /api/managers/{managerId}/pending-requests` | Requested skills from your team | 200 | 404 |

## Add your own part

1. Copy the folder `backend/app/catalog/` and rename it. It has `models.py`, `dao.py`, `service.py`, `controller.py` and `schemas.py`.
2. Add any new tables to `backend/schema.sql`.
3. In `backend/app/main.py`, add your router with `app.include_router(...)`. Register your own error types the same way the existing ones are.
4. Put your pages in `frontend/` and call `requireSignIn()` from `session.js` at the top of each page.
5. Write unit tests in `backend/tests/` using your in-memory DAO, so they do not need PostgreSQL.

## Data

The sponsor's spreadsheet in `sample data/` is the source of truth for tables and allowed values. If anything here disagrees with it, the spreadsheet wins.
