#!/usr/bin/env bash
# provision.sh — one-time (re-runnable) creation of the GCP infrastructure.
# Prereqs: gcloud installed and `gcloud auth login` done; billing linked to the project.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh

gcloud config set project "$PROJECT_ID"

echo "== Enabling APIs"
gcloud services enable run.googleapis.com sqladmin.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com cloudbuild.googleapis.com storage.googleapis.com \
  billingbudgets.googleapis.com cloudresourcemanager.googleapis.com iap.googleapis.com

echo "== Artifact Registry"
gcloud artifacts repositories describe "$AR_REPO" --location "$REGION" >/dev/null 2>&1 ||
  gcloud artifacts repositories create "$AR_REPO" --repository-format docker --location "$REGION"

echo "== Service account"
gcloud iam service-accounts describe "$SERVICE_ACCOUNT" >/dev/null 2>&1 ||
  gcloud iam service-accounts create "$SERVICE_ACCOUNT_NAME" --display-name "Skills catalog Cloud Run"
for role in roles/cloudsql.client roles/secretmanager.secretAccessor; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member "serviceAccount:$SERVICE_ACCOUNT" --role "$role" --condition=None --quiet >/dev/null
done

echo "== Cloud Build permissions (new projects build as the default compute service account)"
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format 'value(projectNumber)')"
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member "serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role roles/cloudbuild.builds.builder --condition=None --quiet >/dev/null

echo "== Storage bucket"
gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 ||
  gcloud storage buckets create "gs://$BUCKET" --location "$REGION" \
    --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member "serviceAccount:$SERVICE_ACCOUNT" --role roles/storage.objectAdmin >/dev/null
gcloud storage cp "$SEED_XLSX" "gs://$BUCKET/seed/seed-data.xlsx"

echo "== Cloud SQL (takes several minutes the first time)"
if ! gcloud sql instances describe "$SQL_INSTANCE" >/dev/null 2>&1; then
  # Public IP with NO authorized networks: reachable only through Cloud Run's
  # built-in Cloud SQL connection, not from the internet.
  gcloud sql instances create "$SQL_INSTANCE" --database-version POSTGRES_16 \
    --tier "$SQL_TIER" --region "$REGION" --edition ENTERPRISE \
    --storage-size 10 --storage-type SSD --no-storage-auto-increase \
    --availability-type zonal --backup-start-time 08:00
fi
gcloud sql databases describe "$DB_NAME" --instance "$SQL_INSTANCE" >/dev/null 2>&1 ||
  gcloud sql databases create "$DB_NAME" --instance "$SQL_INSTANCE"

echo "== DB user, password and connection-string secret"
if ! gcloud secrets describe "$DATABASE_URL_SECRET" >/dev/null 2>&1; then
  PASSWORD="$(openssl rand -hex 24)"   # hex only, so it is safe inside a URL
  if gcloud sql users list --instance "$SQL_INSTANCE" --format 'value(name)' | grep -qx "$DB_USER"; then
    gcloud sql users set-password "$DB_USER" --instance "$SQL_INSTANCE" --password "$PASSWORD"
  else
    gcloud sql users create "$DB_USER" --instance "$SQL_INSTANCE" --password "$PASSWORD"
  fi
  URL="postgresql+psycopg://${DB_USER}:${PASSWORD}@/${DB_NAME}?host=/cloudsql/${SQL_CONNECTION}"
  printf '%s' "$URL" | gcloud secrets create "$DATABASE_URL_SECRET" --replication-policy automatic --data-file=-
else
  echo "Secret $DATABASE_URL_SECRET already exists, keeping it."
fi

echo "== Budget alerts (needs billing admin; skipped with a note if not allowed)"
BILLING="$(gcloud billing projects describe "$PROJECT_ID" --format 'value(billingAccountName)' | sed 's|billingAccounts/||')"
if [ -n "$BILLING" ]; then
  gcloud billing budgets create --billing-account "$BILLING" --display-name "skills-catalog" \
    --budget-amount 50USD --filter-projects "projects/$PROJECT_ID" \
    --threshold-rule percent=0.5 --threshold-rule percent=1.0 2>/dev/null ||
    echo "Could not create a budget (already exists or no permission). Add one in Console > Billing > Budgets."
fi

echo "Done. Next: INVOKERS=\"user:you@example.com\" ./deploy/deploy.sh"
