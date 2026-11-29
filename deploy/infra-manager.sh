#!/usr/bin/env bash
# infra-manager.sh — deploys deploy/terraform/ with Google Cloud Infrastructure Manager.
# Alternative to provision.sh + deploy.sh. Do NOT run both on the same project.
#
#   INVOKERS="user:you@gmail.com" ./deploy/infra-manager.sh up       # create/update everything
#   ./deploy/infra-manager.sh down                                   # destroy everything it created
#
# NOT yet run end to end: expect to fix small things on the first attempt.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh

DEPLOYMENT="${DEPLOYMENT:-skills-catalog}"
IM_SA_NAME="${IM_SA_NAME:-infra-manager}"
IM_SA="${IM_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
TF_DIR="deploy/terraform"
INPUTS_BASE="project_id=${PROJECT_ID},region=${REGION},invokers=${INVOKERS// /,}"

apply() { # $1 = image
  gcloud infra-manager deployments apply "$DEPLOYMENT" --location "$REGION" \
    --service-account "projects/${PROJECT_ID}/serviceAccounts/${IM_SA}" \
    --local-source "$TF_DIR" --input-values "${INPUTS_BASE},image=$1"
}

setup_runner() {
  gcloud services enable config.googleapis.com iam.googleapis.com serviceusage.googleapis.com \
    cloudresourcemanager.googleapis.com
  gcloud iam service-accounts describe "$IM_SA" >/dev/null 2>&1 ||
    gcloud iam service-accounts create "$IM_SA_NAME" --display-name "Infrastructure Manager runner"
  # Infrastructure Manager runs Terraform as this account, so it needs rights to create everything.
  for role in roles/config.agent roles/run.admin roles/cloudsql.admin roles/storage.admin \
    roles/secretmanager.admin roles/artifactregistry.admin roles/iam.serviceAccountAdmin \
    roles/iam.serviceAccountUser roles/resourcemanager.projectIamAdmin roles/serviceusage.serviceUsageAdmin; do
    gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$IM_SA" \
      --role "$role" --condition=None --quiet >/dev/null
  done
}

case "${1:-}" in
  up)
    [ -n "$INVOKERS" ] || { echo "Set INVOKERS, e.g. INVOKERS=\"user:you@gmail.com\""; exit 1; }
    gcloud config set project "$PROJECT_ID"
    setup_runner
    echo "== 1/4 Infrastructure (placeholder image on first run)"
    if gcloud infra-manager deployments describe "$DEPLOYMENT" --location "$REGION" >/dev/null 2>&1; then
      apply "$IMAGE"
    else
      apply "us-docker.pkg.dev/cloudrun/container/hello"
    fi
    echo "== 2/4 Seed spreadsheet"
    gcloud storage cp "$SEED_XLSX" "gs://$BUCKET/seed/seed-data.xlsx"
    echo "== 3/4 Build and push the real image"
    gcloud builds submit --tag "$IMAGE" .
    echo "== 4/4 Re-apply with the real image, then run schema + seed"
    apply "$IMAGE"
    gcloud run jobs execute "$INIT_JOB" --region "$REGION" --wait
    gcloud infra-manager deployments describe "$DEPLOYMENT" --location "$REGION" \
      --format 'value(terraformBlueprint.outputs)' || true
    echo "Open it with: gcloud run services proxy $SERVICE --region $REGION --port 8080"
    ;;
  down)
    read -r -p "Type the project ID ($PROJECT_ID) to delete everything: " answer
    [ "$answer" = "$PROJECT_ID" ] || { echo "Cancelled."; exit 1; }
    gcloud infra-manager deployments delete "$DEPLOYMENT" --location "$REGION" --quiet
    ;;
  *)
    echo "Usage: $0 up|down"; exit 1 ;;
esac
