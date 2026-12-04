#!/usr/bin/env bash
# teardown.sh — DELETES the service, job, database (and its data), bucket, secret, image repo and
# service account created by provision.sh + deploy.sh. If you deployed with Terraform, use
# `./deploy/infra-manager.sh down` instead.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh
read -r -p "Type the project ID ($PROJECT_ID) to delete everything: " answer
[ "$answer" = "$PROJECT_ID" ] || { echo "Cancelled."; exit 1; }
gcloud config set project "$PROJECT_ID"
gcloud run services delete "$SERVICE" --region "$REGION" --quiet || true
gcloud run jobs delete "$INIT_JOB" --region "$REGION" --quiet || true
gcloud sql instances delete "$SQL_INSTANCE" --quiet || true
gcloud storage rm -r "gs://$BUCKET" --quiet || true
gcloud secrets delete "$DATABASE_URL_SECRET" --quiet || true
gcloud artifacts repositories delete "$AR_REPO" --location "$REGION" --quiet || true
gcloud iam service-accounts delete "$SERVICE_ACCOUNT" --quiet || true
echo "Torn down. The project itself and any budget alert are left in place."
