#!/usr/bin/env bash
# Deploy web-fetcher-mcp to Cloud Run (europe-north1).
# Prerequisites: gcloud auth, Artifact Registry repo, WEB_FETCHER_API_KEY set.
set -euo pipefail

PROJECT="${GCLOUD_PROJECT:?Set GCLOUD_PROJECT}"
REGION="europe-north1"
SERVICE="web-fetcher-mcp"
REPO="${ARTIFACT_REPO:-web-fetcher-mcp}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/${REPO}/${SERVICE}:latest"
API_KEY="${WEB_FETCHER_API_KEY:?Set WEB_FETCHER_API_KEY}"

echo "==> Building image: ${IMAGE}"
docker build --platform linux/amd64 -t "${IMAGE}" .

echo "==> Pushing image"
docker push "${IMAGE}"

echo "==> Deploying to Cloud Run"
gcloud run deploy "${SERVICE}" \
  --image "${IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --min-instances 0 \
  --max-instances 5 \
  --concurrency 1 \
  --cpu 1 \
  --memory 2Gi \
  --timeout 60 \
  --set-env-vars "WEB_FETCHER_API_KEY=${API_KEY}" \
  --allow-unauthenticated

echo "==> Service URL:"
gcloud run services describe "${SERVICE}" \
  --region "${REGION}" \
  --format "value(status.url)"
