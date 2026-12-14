#!/usr/bin/env bash
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID to your billing-enabled Google Cloud project ID}"

REGION="${REGION:-asia-south1}"
REPOSITORY="${REPOSITORY:-damaruk}"
SQL_INSTANCE="${SQL_INSTANCE:-damaruk-postgres}"
DB_NAME="${DB_NAME:-damaruk}"
DB_USER="${DB_USER:-damaruk}"
API_SERVICE="${API_SERVICE:-damaruk-api}"
MCP_SERVICE="${MCP_SERVICE:-damaruk-mcp}"
SECRET_NAME="${SECRET_NAME:-damaruk-database-url}"

gcloud config set project "$PROJECT_ID"
gcloud services enable \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  run.googleapis.com \
  secretmanager.googleapis.com \
  sqladmin.googleapis.com

gcloud artifacts repositories describe "$REPOSITORY" \
  --location="$REGION" >/dev/null 2>&1 || \
  gcloud artifacts repositories create "$REPOSITORY" \
    --repository-format=docker \
    --location="$REGION"

if ! gcloud sql instances describe "$SQL_INSTANCE" >/dev/null 2>&1; then
  gcloud sql instances create "$SQL_INSTANCE" \
    --database-version=POSTGRES_16 \
    --tier=db-f1-micro \
    --region="$REGION" \
    --storage-type=SSD \
    --storage-size=10 \
    --backup-start-time=03:00
fi

gcloud sql databases describe "$DB_NAME" \
  --instance="$SQL_INSTANCE" >/dev/null 2>&1 || \
  gcloud sql databases create "$DB_NAME" --instance="$SQL_INSTANCE"

DB_PASSWORD="$(openssl rand -hex 24)"
if gcloud sql users list --instance="$SQL_INSTANCE" \
  --filter="name=$DB_USER" --format='value(name)' | grep -q "^${DB_USER}$"; then
  gcloud sql users set-password "$DB_USER" \
    --instance="$SQL_INSTANCE" \
    --password="$DB_PASSWORD"
else
  gcloud sql users create "$DB_USER" \
    --instance="$SQL_INSTANCE" \
    --password="$DB_PASSWORD"
fi

CONNECTION_NAME="$(gcloud sql instances describe "$SQL_INSTANCE" \
  --format='value(connectionName)')"
DATABASE_URL="postgresql+psycopg://${DB_USER}:${DB_PASSWORD}@/${DB_NAME}?host=/cloudsql/${CONNECTION_NAME}"
if ! gcloud secrets describe "$SECRET_NAME" >/dev/null 2>&1; then
  printf '%s' "$DATABASE_URL" | gcloud secrets create "$SECRET_NAME" \
    --replication-policy=automatic \
    --data-file=-
else
  printf '%s' "$DATABASE_URL" | \
    gcloud secrets versions add "$SECRET_NAME" --data-file=-
fi

API_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY}/api:latest"
MCP_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY}/mcp:latest"
gcloud builds submit --tag "$API_IMAGE" .
gcloud builds submit --tag "$MCP_IMAGE" -f Dockerfile.mcp .

gcloud run deploy "$MCP_SERVICE" \
  --image="$MCP_IMAGE" \
  --region="$REGION" \
  --port=9000 \
  --no-allow-unauthenticated
MCP_URL="$(gcloud run services describe "$MCP_SERVICE" \
  --region="$REGION" --format='value(status.url)')"

PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" \
  --format='value(projectNumber)')"
CLOUD_RUN_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
gcloud secrets add-iam-policy-binding "$SECRET_NAME" \
  --member="serviceAccount:${CLOUD_RUN_SA}" \
  --role=roles/secretmanager.secretAccessor
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${CLOUD_RUN_SA}" \
  --role=roles/cloudsql.client
gcloud run services add-iam-policy-binding "$MCP_SERVICE" \
  --region="$REGION" \
  --member="serviceAccount:${CLOUD_RUN_SA}" \
  --role=roles/run.invoker

MCP_JSON="{\"local\":{\"url\":\"${MCP_URL}/mcp\",\"auth\":\"gcp-id-token\"}}"
gcloud run deploy "$API_SERVICE" \
  --image="$API_IMAGE" \
  --region="$REGION" \
  --port=8000 \
  --add-cloudsql-instances="$CONNECTION_NAME" \
  --set-secrets="DATABASE_URL=${SECRET_NAME}:latest" \
  --update-env-vars="^;^MCP_SERVERS_JSON=${MCP_JSON};LLM_BASE_URL=" \
  --no-allow-unauthenticated

echo "API service URL: $(gcloud run services describe "$API_SERVICE" \
  --region="$REGION" --format='value(status.url)')"
echo "MCP service URL: $MCP_URL"
echo "Deployment is private. Use: gcloud run services proxy $API_SERVICE --region=$REGION"
