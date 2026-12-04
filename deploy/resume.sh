#!/usr/bin/env bash
# resume.sh — starts the Cloud SQL instance stopped by pause.sh. Takes a minute or two before the site works.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh
gcloud sql instances patch "$SQL_INSTANCE" --project "$PROJECT_ID" --activation-policy ALWAYS --quiet
echo "Database started."
