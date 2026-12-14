# Google Cloud deployment

This deployment creates:

- private Cloud Run API service;
- private Cloud Run MCP service;
- Cloud SQL PostgreSQL;
- Secret Manager database credential;
- Artifact Registry Docker images.

The Electron desktop remains local. The API uses a Cloud Run identity token to
invoke the private MCP service.

## Prerequisites

1. A billing-enabled Google Cloud project.
2. Google Cloud CLI authenticated with an account that can create Cloud Run,
   Cloud SQL, Artifact Registry, Cloud Build, and Secret Manager resources.
3. Docker is not required; Cloud Build builds the images.

## Create and enable a Google Cloud project

1. Open <https://console.cloud.google.com/projectcreate>.
2. Enter a project name, for example `Damaruk`.
3. Save the resulting **Project ID** (this is different from the display name).
4. Open <https://console.cloud.google.com/billing>.
5. Create or select a billing account.
6. Open <https://console.cloud.google.com/billing/projects>.
7. Select the Damaruk project, click **Manage billing**, and link the billing
   account.
8. Verify locally:

```bash
gcloud projects list
gcloud billing projects describe "YOUR_PROJECT_ID" \
  --format="value(billingEnabled)"
```

The result must be `True`.

> Cloud SQL and Cloud Run/Cloud Build usage may incur charges after deployment.
> Review current Google Cloud pricing and budgets before continuing.

## Confirm the active project

```bash
gcloud config set project "YOUR_PROJECT_ID"
gcloud auth application-default login
gcloud auth application-default set-quota-project "YOUR_PROJECT_ID"
```

Then run the deployment commands below.

## Deploy

From the repository root:

```bash
export PROJECT_ID="your-billing-enabled-project-id"
export REGION="asia-south1"
./deploy/gcp/deploy.sh
```

The script creates billable resources.

## Local access to the private API

```bash
gcloud run services proxy damaruk-api \
  --project="$PROJECT_ID" \
  --region="$REGION" \
  --port=8000
```

Then run the Electron app. Its default API address is `http://127.0.0.1:8000`.

## Important production limitation

Cloud deployment sets `LLM_BASE_URL` empty, so the local Ollama fallback is used.
Before public use, select one of:

- a hosted OpenAI-compatible model;
- a self-hosted Ollama GPU VM;
- a fully local Electron/backend deployment.

The API is deliberately private until authentication and per-user conversation
isolation are implemented.
