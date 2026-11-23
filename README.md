# Workforce Planner — Skills Catalog & Inventory

## What this is

The backend and API for the Workforce Planner's skills catalog. It covers three use cases:

| ID | Use case |
|---|---|
| WP-01 | View Skills Catalog — skills grouped by type, with status and the number of approved resources |
| WP-03 | Add a Skill to Catalog — create a skill with a name and type, saved as Approved; duplicate names are rejected |
| WP-04 | Edit or Cancel a Skill — change name, type or status through one shared update; cancelling just sets status to Canceled |

**Not included yet:** any other stakeholder group's features (those are separate, later work). There is no skill description field and no skill category management. Sign in is a temporary name picker, not real authentication — see "Sign in" below.

The code is organized by feature (see `backend/app/catalog/`) so other stakeholder groups can add their own feature folder the same way — see "How to add your own feature" below.

## Run it (Mac & Linux)

PostgreSQL must already be installed and running before you start.

```bash
./setup.sh   # once, to create the venv, database, tables, .env and seed data
./run.sh     # every time after that, to start the server
```

The app (frontend and API together) is then at `http://127.0.0.1:8000`, with the automatic API docs at `http://127.0.0.1:8000/docs`.

To run the tests:
```bash
cd backend && pytest
```

### Windows (PowerShell)

*Not tested on Windows yet. Tell the group if a step fails.*

Before you start:
- Install Python 3.12 or newer from python.org. Tick "Add Python to PATH".
- Install PostgreSQL from postgresql.org. Remember the password you choose for the postgres user.
- Close and reopen PowerShell.

Then run:
```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
createdb -U postgres workforce_planner
psql -U postgres -d workforce_planner -f schema.sql
copy .env.example .env
```

Open `.env` and set:
```
DATABASE_URL=postgresql+psycopg://postgres:YOURPASSWORD@localhost:5432/workforce_planner
```

Then:
```powershell
python scripts\seed_from_xlsx.py "..\sample data\<spreadsheet name>.xlsx" --demo
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

To start again later: open PowerShell, then `cd backend`, then `.venv\Scripts\Activate.ps1`, then `uvicorn app.main:app --reload`.

If something goes wrong:
- **"running scripts is disabled"**: run `Set-ExecutionPolicy -Scope Process Bypass`, then try the activate line again.
- **"createdb is not recognized"**: add `C:\Program Files\PostgreSQL\16\bin` to PATH, then reopen PowerShell.
- **"password authentication failed"**: the password in `.env` is wrong.

## API

All endpoints are under `/api`, use JSON, and camelCase field names.

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `GET /api/skills` | Catalog grouped by type | 200 | |
| `GET /api/skill-types` | The four skill types | 200 | |
| `GET /api/skills/{id}` | One skill | 200 | 404 |
| `POST /api/skills` | Create a skill | 201 | 409, 422 |
| `PUT /api/skills/{id}` | Update or cancel a skill | 200 | 404, 409, 422 |

### `GET /api/skills`

Response `200`:
```json
[
  {
    "skillType": "Technology",
    "skills": [
      { "skillId": 1, "skillName": "Java", "status": "Approved", "resourceCount": 2 },
      { "skillId": 2, "skillName": "C++", "status": "Approved", "resourceCount": 0 }
    ]
  },
  {
    "skillType": "Experience",
    "skills": [
      { "skillId": 4, "skillName": "Project Management", "status": "Approved", "resourceCount": 1 }
    ]
  }
]
```

### `GET /api/skill-types`

Response `200`:
```json
["Knowledge", "Experience", "Technology", "Other"]
```

### `GET /api/skills/{id}`

Response `200`:
```json
{ "skillId": 1, "skillName": "Java", "skillType": "Technology", "status": "Approved", "resourceCount": 2 }
```

Response `404` (unknown id):
```json
{ "error": "NOT_FOUND", "message": "No skill with id 999." }
```

### `POST /api/skills`

Request body:
```json
{ "skillName": "Data Analysis", "skillType": "Technology" }
```

Response `201`:
```json
{ "skillId": 13, "skillName": "Data Analysis", "skillType": "Technology", "status": "Approved", "resourceCount": 0 }
```

Response `409` (name already used, after trimming and ignoring case):
```json
{ "error": "DUPLICATE_NAME", "message": "A skill named Java already exists. Edit the existing skill instead." }
```

Response `422`: an empty name, a name over 100 characters, or a `skillType` that isn't one of the four.

### `PUT /api/skills/{id}`

Request body (every field required, including when only cancelling):
```json
{ "skillName": "Java", "skillType": "Technology", "status": "Canceled" }
```

Response `200`:
```json
{ "skillId": 1, "skillName": "Java", "skillType": "Technology", "status": "Canceled", "resourceCount": 2 }
```

Errors: `404` if the id doesn't exist, `409` for a duplicate name (same shape as above, ignoring the skill being edited), `422` for invalid input, same rules as `POST`.

## General User

Pages: `frontend/my-skills.html` (view your own skills, cancel a Requested one) and `frontend/browse.html` (search and filter the catalog, request a skill).

Who you are is decided by the temporary sign in — see "Sign in" below.

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `GET /api/people` | People for the "Viewing as" dropdown | 200 | |
| `GET /api/people/{personId}/skills` | That person's skills, whatever their status | 200 | 404 |
| `GET /api/browse-skills?personId=&search=&skillType=` | Approved skills, each with that person's status (`myStatus`, null if none) | 200 | |
| `POST /api/people/{personId}/skills` body `{"skillId": 1}` | Request a skill | 201 | 404, 409 `ALREADY_ON_PROFILE` |
| `PUT /api/people/{personId}/skills/{skillId}/cancel` | Cancel a Requested skill | 200 | 404, 409 `CANNOT_CANCEL` |

## Sign in

There are no passwords, because the sponsor's data model has none. `frontend/login.html` lets a person pick their own name from the real company directory (`GET /api/people`, 988 people) and signs them in as that person — no server session, just `personId`, `personName` and `isAdmin` saved in the browser's `localStorage`. Sign out clears those three values. The shared logic lives in `frontend/session.js` (`getSession`, `signIn`, `signOut`, `requireSignIn`, `requireAdmin`); every other page calls into it instead of handling sign in itself.

**This is not secure.** Anyone can pick any name, including an admin's. It's a stand-in for the demo until a teammate adds real sign in (password or company login).

**Which pages need what:**
- `my-skills.html`, `browse.html` — anyone signed in.
- `index.html`, `add.html`, `edit.html` (Workforce Planner) — signed in **and** an admin (`person.is_admin = 1`). A non-admin who tries is sent to `my-skills.html` instead.
- Nobody signed in, on any of the above, or opening the site's root address (`/`): sent to `login.html`.

## How to add your own feature

1. Copy the `backend/app/catalog/` folder as a starting pattern: `models.py` (your tables as SQLAlchemy models), `dao.py` (an abstract DAO plus at least an in-memory implementation for tests), `service.py` (your business rules, independent of HTTP and SQL), `controller.py` (thin FastAPI routes that call your service), `schemas.py` (request/response shapes).
2. Add any new tables to `schema.sql`.
3. In `backend/app/main.py`, import your router and call `app.include_router(...)` the same way `catalog_router` is included. If your service raises its own exceptions, register an `@app.exception_handler(...)` for each, the same way `DuplicateSkillNameError` etc. are handled.
4. Add your unit tests under `backend/tests/`, using your in-memory DAO so they don't need PostgreSQL.

## Data model

The source of truth for tables, columns and allowed values is the sponsor's spreadsheet: `sample data/SE4485 Fall 2026 Project for sponsor Jeff Buchmiller - Data Model and Sample Data.xlsx`. If any other document (including this README) disagrees with it, the spreadsheet wins.
