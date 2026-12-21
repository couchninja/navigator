#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

GCP_PROJECT="${GCP_PROJECT:-navigator-web-demo}"
GCP_REGION="${GCP_REGION:-europe-west1}"
SERVICE_NAME="${CLOUD_RUN_SERVICE:-navigator-web-demo}"
image="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT}/navigator/web-demo:latest"

gcloud config set project "$GCP_PROJECT"
gcloud builds submit --tag "$image"

gcloud run deploy "$SERVICE_NAME" \
  --image="$image" \
  --region="$GCP_REGION" \
  --platform=managed \
  --allow-unauthenticated \
  --min-instances=0 \
  --max-instances=2 \
  --cpu=1 \
  --memory=2Gi \
  --timeout=120 \
  --concurrency=20 \
  --port=8080
