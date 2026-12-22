#!/bin/bash
# Deploy ws-relay to Cloud Run (GCP fronting endpoint)
set -e
PROJECT=${GCP_PROJECT:?set GCP_PROJECT}
REGION=us-central1
gcloud run deploy ws-relay \
  --source . \
  --project "$PROJECT" \
  --region "$REGION" \
  --allow-unauthenticated \
  --port 8080
echo "Relay URL: https://YOUR-RELAY.run.app"
