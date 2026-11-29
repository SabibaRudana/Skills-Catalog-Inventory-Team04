#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh
gcloud sql instances patch "$SQL_INSTANCE" --project "$PROJECT_ID" --activation-policy ALWAYS --quiet
echo "Database started."
