# Navigator web demo on Google Cloud Run

Runs [navigator/web_demo_main.py](../navigator/web_demo_main.py): the earth–sun 3D viewer and `/api/*` routes only (no BLE hub or GPIO).

## Prerequisites

- gcloud:
```
brew update && brew install --cask gcloud-cli
pixi run gcloud auth login

```

- A GCP project with billing enabled
- APIs enabled (once per project):

## One-time setup

Set project and region:

```sh
export GCP_PROJECT=navigator-web-demo
export GCP_REGION=europe-west1
gcloud config set project "$GCP_PROJECT"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com serviceusage.googleapis.com
```

Create an Artifact Registry repo (once):

```sh
gcloud artifacts repositories create navigator \
  --repository-format=docker \
  --location="$GCP_REGION"
```

See it [here](https://console.cloud.google.com/artifacts?project=navigator-web-demo)

## Build and deploy

From the repository root:

```sh
pixi run cloud-run-deploy
```

Cloud Build pushes the image, then deploys to Cloud Run (scale to zero, 2Gi, 120s request timeout).

Optional env overrides (defaults shown): `GCP_PROJECT`, `GCP_REGION`, `CLOUD_RUN_SERVICE` (`navigator-web-demo`).

The service URL is printed at the end of deploy. First request after idle may take 10–30+ seconds while the container starts and Python imports astronomy deps.

## GitHub Actions

[`.github/workflows/cloud-run-deploy.yml`](../.github/workflows/cloud-run-deploy.yml) runs `pixi run cloud-run-deploy` on every push to **`master`**.

**Repository secret**

| Name | Value |
|------|--------|
| `GCP_SA_KEY` | JSON key for a deploy service account |

# In Google [https://console.cloud.google.com/](Cloud Console) with project navigator-web-demo:

IAM & Admin → Service accounts → Create service account
name github-deploy, id github-deploy
Grant roles on **`github-deploy`** (project level):

- Cloud Build Editor
- Cloud Run Admin
- Artifact Registry Writer
- Service Account User
- Storage Object Admin (upload to `gs://PROJECT_cloudbuild`)
- **Service Usage Consumer** (`serviceusage.services.use`; GHA often fails without this)

If `gcloud builds submit` still reports forbidden access to `PROJECT_cloudbuild`, bind the bucket explicitly:

```sh
PROJECT=navigator-web-demo
SA=github-deploy@${PROJECT}.iam.gserviceaccount.com
gcloud storage buckets add-iam-policy-binding "gs://${PROJECT}_cloudbuild" \
  --member="serviceAccount:$SA" \
  --role=roles/storage.objectAdmin
```

Grant the **Cloud Build service account** `Cloud Run Admin` and `Service Account User` so it can push the image to Run after the build:
```
PROJECT=navigator-web-demo
NUM=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')
CB="${NUM}@cloudbuild.gserviceaccount.com"
gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$CB" --role=roles/run.admin
gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$CB" --role=roles/iam.serviceAccountUser
```

Add key to the user:
Service accounts → github-deploy → Keys → Add key → Create new key → JSON.

On github:
Repo → Settings → Secrets and variables → Actions → New repository secret
GCP_SA_KEY -> copy json contents

# Check if the service is active:
https://console.cloud.google.com/run/detail/europe-west1/navigator-web-demo/observability/metrics?project=navigator-web-demo

## Local smoke test

```sh
docker build -t navigator-web-demo .
docker run --rm -p 8080:8080 navigator-web-demo
```

Open http://localhost:8080

Or without Docker:

```sh
PORT=8080 pixi run web-demo
```
