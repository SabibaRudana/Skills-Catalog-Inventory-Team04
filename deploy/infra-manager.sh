#!/usr/bin/env bash
# infra-manager.sh — deploys deploy/terraform/ with Google Cloud Infrastructure Manager.
# Alternative to provision.sh + deploy.sh. Do NOT use both on the same project.
#
#   INVOKERS="user:you@gmail.com user:b@gmail.com" ./deploy/infra-manager.sh up   # create, or update for a release
#   ./deploy/infra-manager.sh down                                                # destroy everything it created
#
# `up` is safe to re-run and is also the release command (rebuilds the image, re-applies, re-seeds).
# Prereqs: gcloud installed, `gcloud auth login` done, billing linked to the project.
# Settings come from deploy/config.sh; DEPLOYMENT and IM_SA_NAME can be overridden here too.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh

DEPLOYMENT="${DEPLOYMENT:-skills-catalog}"
IM_SA_NAME="${IM_SA_NAME:-infra-manager}"
IM_SA="${IM_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
TF_DIR="deploy/terraform"
# Terraform variables (see deploy/terraform/variables.tf). INVOKERS is space separated, Terraform wants commas.
INPUTS_BASE="project_id=${PROJECT_ID},region=${REGION},invokers=${INVOKERS// /,}"

# Uploads deploy/terraform/ and runs `terraform apply` in Infrastructure Manager. $1 = container image.
apply() {
  gcloud infra-manager deployments apply "$DEPLOYMENT" --location "$REGION" \
    --service-account "projects/${PROJECT_ID}/serviceAccounts/${IM_SA}" \
    --local-source "$TF_DIR" --input-values "${INPUTS_BASE},image=$1"
}

# Creates the service account Infrastructure Manager runs Terraform as. Idempotent.
# `down` does not remove it; delete it by hand when you are done with the project.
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
    # Cloud Run needs an existing image, but our Artifact Registry repo is created by this same
    # Terraform. So the very first apply uses Google's public hello image; later runs keep the real one.
    echo "== 1/4 Infrastructure (placeholder image on first run)"
    if gcloud infra-manager deployments describe "$DEPLOYMENT" --location "$REGION" >/dev/null 2>&1; then
      apply "$IMAGE"
    else
      apply "us-docker.pkg.dev/cloudrun/container/hello"
    fi
    echo "== 2/4 Seed spreadsheet (read by the init job from the bucket Terraform just made)"
    gcloud storage cp "$SEED_XLSX" "gs://$BUCKET/seed/seed-data.xlsx"
    echo "== 3/4 Build and push the real image (tag :latest, same as deploy.sh)"
    gcloud builds submit --tag "$IMAGE" .
    # On the first run this swaps the hello placeholder for the real image.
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
