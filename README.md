# Workforce Planner — Skills Catalog & Inventory

## What this is

The backend and API for the Workforce Planner's skills catalog. It covers three use cases:

| ID | Use case |
|---|---|
| WP-01 | View Skills Catalog — skills grouped by type, with status and the number of approved resources |
| WP-03 | Add a Skill to Catalog — create a skill with a name and type, saved as Approved; duplicate names are rejected |
| WP-04 | Edit or Cancel a Skill — change name, type or status through one shared update; cancelling just sets status to Canceled |

**Not included yet:** any other stakeholder group's features (those are separate, later work). There is no skill description field, no skill category management, and no login/auth.

The code is organized by feature (see `backend/app/catalog/`) so other stakeholder groups can add their own feature folder the same way — see "How to add your own feature" below.

## Setup

Requirements: Python 3.12+ (this project was built and tested on 3.13), PostgreSQL running locally.

1. **Install dependencies**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Create the PostgreSQL database**
   ```bash
   createdb workforce_planner
   ```

3. **Configure the connection**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `DATABASE_URL` to your local Postgres connection, for example:
   ```
   DATABASE_URL=postgresql+psycopg://your_username@localhost:5432/workforce_planner
   ```

4. **Create the tables**
   ```bash
   psql -d workforce_planner -f schema.sql
   ```

5. **Seed the database** from the sponsor's spreadsheet (see "Data model" below for its location). Run from `backend/`:
   ```bash
   python scripts/seed_from_xlsx.py "../sample data/SE4485 Fall 2026 Project for sponsor Jeff Buchmiller - Data Model and Sample Data.xlsx"
   ```
   Add `--demo` to also insert a few sample `person_skill` rows, since the spreadsheet has none and resource counts would otherwise all be 0. Safe to run more than once.

6. **Start the server**
   ```bash
   uvicorn app.main:app --reload
   ```
   The app (frontend and API together) is now at `http://127.0.0.1:8000`. The automatic API docs are at `http://127.0.0.1:8000/docs`.

7. **Run the tests** (from `backend/`; `pytest.ini` sets `pythonpath` so plain `pytest` works too)
   ```bash
   pytest
   ```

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

## How to add your own feature

1. Copy the `backend/app/catalog/` folder as a starting pattern: `models.py` (your tables as SQLAlchemy models), `dao.py` (an abstract DAO plus at least an in-memory implementation for tests), `service.py` (your business rules, independent of HTTP and SQL), `controller.py` (thin FastAPI routes that call your service), `schemas.py` (request/response shapes).
2. Add any new tables to `schema.sql`.
3. In `backend/app/main.py`, import your router and call `app.include_router(...)` the same way `catalog_router` is included. If your service raises its own exceptions, register an `@app.exception_handler(...)` for each, the same way `DuplicateSkillNameError` etc. are handled.
4. Add your unit tests under `backend/tests/`, using your in-memory DAO so they don't need PostgreSQL.

## Data model

The source of truth for tables, columns and allowed values is the sponsor's spreadsheet: `sample data/SE4485 Fall 2026 Project for sponsor Jeff Buchmiller - Data Model and Sample Data.xlsx`. If any other document (including this README) disagrees with it, the spreadsheet wins.
