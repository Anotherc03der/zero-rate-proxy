#!/bin/bash
# Deploy ws-relay to Cloud Run (GCP fronting endpoint)
set -e
PROJECT=infra-buffer-347200
REGION=us-central1
gcloud run deploy ws-relay \
  --source . \
  --project "$PROJECT" \
  --region "$REGION" \
  --allow-unauthenticated \
  --port 8080
echo "Relay URL: https://ws-relay-661708341500.us-central1.run.app"
