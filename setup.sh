#!/usr/bin/env bash
# setup.sh — one-time setup for a new teammate. Safe to run more than once.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
DB_NAME="workforce_planner"
XLSX_PATH="$SCRIPT_DIR/sample data/SE4485 Fall 2026 Project for sponsor Jeff Buchmiller - Data Model and Sample Data.xlsx"

# PostgreSQL must already be installed and running; everything else here
# depends on it.
if ! command -v psql >/dev/null 2>&1 || ! pg_isready >/dev/null 2>&1; then
  echo "PostgreSQL is not installed or not running."
  echo "Install and start it with:"
  echo "  brew install postgresql@16"
  echo "  brew services start postgresql@16"
  exit 1
fi

cd "$BACKEND_DIR"

# Pick a Python 3.10+ interpreter. Plain "python3" can resolve to an older
# system Python (this code uses 3.10's "X | None" syntax), so prefer a
# specific modern version if one is on PATH.
PYTHON_BIN=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
      PYTHON_BIN="$candidate"
      break
    fi
  fi
done

if [ -z "$PYTHON_BIN" ]; then
  echo "No Python 3.10+ interpreter was found on PATH. Install one (e.g. \`brew install python@3.12\`) and try again."
  exit 1
fi

# Virtual environment and dependencies.
if [ ! -d .venv ]; then
  echo "Creating virtual environment with $PYTHON_BIN..."
  "$PYTHON_BIN" -m venv .venv
fi
source .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

# Database, created only if it does not exist yet.
DB_EXISTS="$(psql -tAc "SELECT 1 FROM pg_database WHERE datname = '$DB_NAME'" postgres)"
if [ "$DB_EXISTS" != "1" ]; then
  echo "Creating database $DB_NAME..."
  createdb "$DB_NAME"
else
  echo "Database $DB_NAME already exists, skipping."
fi

# Tables (schema.sql itself is safe to run more than once).
psql -d "$DB_NAME" -f schema.sql

# .env, created only if missing, with your Mac username filled in.
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i '' "s/YOUR_USERNAME/$(whoami)/" .env
  echo "Created .env"
else
  echo ".env already exists, skipping."
fi

# Seed data, including a few demo person_skill rows. Safe to run more than once.
python scripts/seed_from_xlsx.py "$XLSX_PATH" --demo

echo "Setup done. Now run ./run.sh"
