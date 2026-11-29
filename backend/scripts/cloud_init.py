"""Cloud equivalent of setup.sh's database steps, run as a Cloud Run Job.

1. Applies schema.sql (safe to run again).
2. Downloads the seed spreadsheet from gs://$ARCHIVE_BUCKET/seed/ and runs
   seed_from_xlsx.py --sample on it (also safe to run again).

Env: DATABASE_URL, ARCHIVE_BUCKET, optional SEED_OBJECT (default seed/seed-data.xlsx).
"""

import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database import engine  # noqa: E402


def apply_schema():
    sql = (BACKEND_DIR / "schema.sql").read_text()
    raw = engine.raw_connection()
    try:
        cursor = raw.cursor()
        cursor.execute(sql)
        raw.commit()
    finally:
        raw.close()
    print("Schema applied.")


def seed():
    from google.cloud import storage

    bucket_name = os.environ["ARCHIVE_BUCKET"]
    object_name = os.getenv("SEED_OBJECT", "seed/seed-data.xlsx")
    local_path = "/tmp/seed-data.xlsx"
    storage.Client().bucket(bucket_name).blob(object_name).download_to_filename(local_path)
    print(f"Downloaded gs://{bucket_name}/{object_name}")
    subprocess.run(
        [sys.executable, str(BACKEND_DIR / "scripts" / "seed_from_xlsx.py"), local_path, "--sample"],
        check=True,
    )


if __name__ == "__main__":
    if engine is None:
        sys.exit("DATABASE_URL is not set.")
    apply_schema()
    seed()
