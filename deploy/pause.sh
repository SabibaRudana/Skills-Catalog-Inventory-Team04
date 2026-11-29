#!/usr/bin/env bash
# pause.sh — stops the Cloud SQL instance to save credits (storage still bills). resume.sh undoes it.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh
gcloud sql instances patch "$SQL_INSTANCE" --project "$PROJECT_ID" --activation-policy NEVER --quiet
echo "Database stopped. The site will show errors until you run ./deploy/resume.sh"
