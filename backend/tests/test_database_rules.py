# test_database_rules.py — runs the 26 database tests in db/db_tests.sql.
# Skipped if there is no database. Never changes data.

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from dotenv import load_dotenv

load_dotenv()

DB_TESTS = Path(__file__).resolve().parent.parent / "db" / "db_tests.sql"
DATABASE_URL = os.getenv("DATABASE_URL")


def _psql_url(url: str) -> str:
    # psql wants postgresql://, not postgresql+psycopg://
    return re.sub(r"^postgresql\+\w+://", "postgresql://", url)


@pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL is not set")
@pytest.mark.skipif(shutil.which("psql") is None, reason="psql is not installed")
def test_all_database_rules_pass():
    result = subprocess.run(
        ["psql", _psql_url(DATABASE_URL), "-X", "-A", "-t", "-F", "|", "-f", str(DB_TESTS)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    rows = [line.split("|") for line in result.stdout.splitlines() if line.startswith("DB-")]
    assert rows, f"No test results returned.\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"

    failures = [f"{r[0]} ({r[1]}): {r[3]} -> {r[2]}" for r in rows if r[2] != "PASS"]
    assert not failures, "Database rule tests failed:\n" + "\n".join(failures)
    assert len(rows) == 26
