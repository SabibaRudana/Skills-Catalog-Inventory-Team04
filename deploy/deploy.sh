#!/usr/bin/env bash
# deploy.sh — builds the image, applies schema/seed, and deploys the Cloud Run service.
# Safe to re-run for every release.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source deploy/config.sh

if [ -z "$INVOKERS" ]; then
  echo "Set INVOKERS to the Google accounts allowed in, e.g. INVOKERS=\"user:a@gmail.com user:b@gmail.com\""
  exit 1
fi

gcloud config set project "$PROJECT_ID"

echo "== Building image"
gcloud builds submit --tag "$IMAGE" .

COMMON_ENV=(--service-account "$SERVICE_ACCOUNT"
  --set-cloudsql-instances "$SQL_CONNECTION"
  --set-secrets "DATABASE_URL=${DATABASE_URL_SECRET}:latest"
  --set-env-vars "ARCHIVE_BUCKET=${BUCKET}")

echo "== Database init job (schema + seed)"
gcloud run jobs deploy "$INIT_JOB" --image "$IMAGE" --region "$REGION" "${COMMON_ENV[@]}" \
  --command python --args scripts/cloud_init.py --max-retries 0 --task-timeout 600
gcloud run jobs execute "$INIT_JOB" --region "$REGION" --wait

echo "== Deploying service"
gcloud run deploy "$SERVICE" --image "$IMAGE" --region "$REGION" "${COMMON_ENV[@]}" \
  --no-allow-unauthenticated --iap --min-instances 0 --max-instances 3 --memory 512Mi \
  --startup-probe httpGet.path=/health

for member in $INVOKERS; do
  gcloud run services add-iam-policy-binding "$SERVICE" --region "$REGION" \
    --member "$member" --role roles/run.invoker >/dev/null   # lets `gcloud run services proxy` work
  # Lets this account through Identity-Aware Proxy (the Google sign-in page in the browser).
  gcloud iap web add-iam-policy-binding --resource-type=cloud-run --service="$SERVICE" \
    --region "$REGION" --member "$member" --role roles/iap.httpsResourceAccessor >/dev/null
done

URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)')"
echo
echo "Deployed: $URL"
echo "Open it in a browser and sign in with an allowed Google account (Identity-Aware Proxy)."
echo "Fallback without IAP:  gcloud run services proxy $SERVICE --region $REGION --port 8080  then http://127.0.0.1:8080"
