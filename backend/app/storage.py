# storage.py — optional archive of every import upload and export download
# in a Google Cloud Storage bucket. Does nothing unless ARCHIVE_BUCKET is
# set, so local development is unchanged. A storage failure is logged and
# never breaks the request the user made.

import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def archive_file(kind: str, file_name: str, content: bytes, content_type: str | None = None) -> None:
    """Saves content to gs://ARCHIVE_BUCKET/archive/<kind>/<UTC timestamp>-<file_name>."""
    bucket_name = os.getenv("ARCHIVE_BUCKET")
    if not bucket_name:
        return
    try:
        from google.cloud import storage  # imported here so local runs do not need it

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        safe_name = os.path.basename(file_name or "unnamed")
        blob = storage.Client().bucket(bucket_name).blob(f"archive/{kind}/{stamp}-{safe_name}")
        blob.upload_from_string(content, content_type=content_type)
    except Exception:
        logger.exception("Could not archive %s file %s", kind, file_name)
