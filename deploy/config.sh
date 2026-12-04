# Shared settings for the deploy scripts (provision, deploy, infra-manager, pause, resume, teardown).
# Override any value by exporting it first.
# deploy/terraform/ hard-codes the same resource names (skills-db, skills-catalog, skills-db-init, ...):
# if you rename one here, rename it there too.
# The gcloud project ID is usually NOT the display name; check with `gcloud projects list`.
export PROJECT_ID="${PROJECT_ID:-skills-catalog-and-inventory}"
export REGION="${REGION:-us-central1}"

export SQL_INSTANCE="${SQL_INSTANCE:-skills-db}"
export SQL_TIER="${SQL_TIER:-db-f1-micro}"
export DB_NAME="${DB_NAME:-workforce_planner}"
export DB_USER="${DB_USER:-app}"
export DB_PASSWORD_SECRET="${DB_PASSWORD_SECRET:-skills-db-password}"
export DATABASE_URL_SECRET="${DATABASE_URL_SECRET:-skills-database-url}"

export AR_REPO="${AR_REPO:-skills}"
export SERVICE="${SERVICE:-skills-catalog}"
export INIT_JOB="${INIT_JOB:-skills-db-init}"
export SERVICE_ACCOUNT_NAME="${SERVICE_ACCOUNT_NAME:-skills-run}"
export BUCKET="${BUCKET:-${PROJECT_ID}-data}"

export SERVICE_ACCOUNT="${SERVICE_ACCOUNT_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
export SQL_CONNECTION="${PROJECT_ID}:${REGION}:${SQL_INSTANCE}"
export IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/${SERVICE}:latest"

# Google accounts allowed to open the site (space separated), e.g. INVOKERS="user:a@gmail.com user:b@gmail.com" (required by deploy.sh).
# The login page has no passwords, so the service is NOT public.
export INVOKERS="${INVOKERS:-}"

# Seed spreadsheet uploaded by provision.sh / infra-manager.sh and loaded by the skills-db-init job
export SEED_XLSX="${SEED_XLSX:-sample data/SE4485 Fall 2026 Project for sponsor Jeff Buchmiller - Data Model and Sample Data.xlsx}"
