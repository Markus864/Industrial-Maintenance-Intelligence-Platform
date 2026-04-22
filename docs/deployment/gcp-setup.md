# GCP Dev Environment Setup
## One-time provisioning runbook

Run this once when your GCP account is ready. Everything after this is automated via GitHub Actions.

---

## Prerequisites

1. **GCP account** with billing enabled
2. **Terraform CLI** installed: https://developer.hashicorp.com/terraform/install
3. **gcloud CLI** installed: https://cloud.google.com/sdk/docs/install
4. **Project created** in GCP Console

---

## Step 1 — Authenticate gcloud

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
```

---

## Step 2 — Enable required APIs

```bash
gcloud services enable \
  compute.googleapis.com \
  sqladmin.googleapis.com \
  storage.googleapis.com \
  secretmanager.googleapis.com \
  iap.googleapis.com \
  cloudresourcemanager.googleapis.com \
  servicenetworking.googleapis.com
```

---

## Step 3 — Create Terraform state bucket

```bash
gsutil mb -p YOUR_PROJECT_ID -l us-central1 gs://imip-terraform-state
gsutil versioning set on gs://imip-terraform-state
```

---

## Step 4 — Configure Terraform variables

```bash
cd infrastructure/terraform/environments/dev
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars — set project_id and db_password
```

---

## Step 5 — Provision infrastructure

```bash
terraform init
terraform plan   # Review what will be created
terraform apply  # Type 'yes' to confirm
```

This creates (~5-10 minutes):
- VPC + subnet + firewall rules
- Compute Engine VM (e2-standard-4, Ubuntu 24.04)
- Cloud SQL PostgreSQL 15 (private IP)
- Cloud Storage bucket (document storage)
- GCP Secret Manager secrets (empty — populate in Step 6)
- Cloud Armor WAF policy
- IAM bindings

---

## Step 6 — Populate secrets in Secret Manager

```bash
# JWT signing key (generate a strong random string)
echo -n "$(openssl rand -hex 32)" | \
  gcloud secrets versions add imip-dev-jwt-secret-key --data-file=-

# Edge service API key
echo -n "$(openssl rand -hex 24)" | \
  gcloud secrets versions add imip-dev-edge-api-key --data-file=-

# eMaint API key (get from eMaint sandbox)
echo -n "YOUR_EMAINT_API_KEY" | \
  gcloud secrets versions add imip-dev-emaint-api-key --data-file=-

# Anthropic API key (get from console.anthropic.com — needed at Phase 3, Week 14)
echo -n "YOUR_ANTHROPIC_API_KEY" | \
  gcloud secrets versions add imip-dev-anthropic-api-key --data-file=-
```

---

## Step 7 — Set up GitHub Actions secrets

In GitHub repo → Settings → Secrets and variables → Actions, add:

| Secret | Value |
|---|---|
| `GCP_SA_KEY` | Service account JSON key (create via IAM → Service accounts) |
| `GCP_SSH_PRIVATE_KEY` | SSH private key for VM access |

To create the service account key:
```bash
gcloud iam service-accounts keys create sa-key.json \
  --iam-account=imip-dev-vm-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com
# Copy contents of sa-key.json into GitHub secret GCP_SA_KEY
# Delete sa-key.json immediately after
rm sa-key.json
```

Add GitHub Actions variables (not secrets) in the same location:

| Variable | Value |
|---|---|
| `GCP_PROJECT_ID` | your-gcp-project-id |
| `GCP_REGION` | us-central1 |
| `GCP_ZONE` | us-central1-a |
| `GCP_VM_INSTANCE` | imip-dev-vm |
| `DEV_DOMAIN` | your-dev-domain.com |

---

## Step 8 — Deploy the Docker stack

SSH into the VM via IAP:
```bash
gcloud compute ssh imip-dev-vm --zone=us-central1-a --tunnel-through-iap
```

On the VM:
```bash
cd /opt/imip/app

# Create .env from example
cp .env.example .env
# Edit .env — set DATABASE_URL to Cloud SQL private IP, GCP_PROJECT_ID, etc.

# Pull secrets into .env (or let the app read from Secret Manager directly)
# Start the stack
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Run migrations
docker compose exec api alembic upgrade head
```

---

## Step 9 — Verify

```bash
# From VM
curl http://localhost:8000/health
# Expected: {"status":"ok","version":"1.0.0"}

# From your machine (via IAP port forward)
gcloud compute start-iap-tunnel imip-dev-vm 443 --local-host-port=localhost:8443 --zone=us-central1-a
curl -k https://localhost:8443/health
```

---

## Post-Cutover: Downsize GCP to Dev Instance

After production go-live (on-prem), resize VM to minimal:
```bash
gcloud compute instances stop imip-dev-vm --zone=us-central1-a
gcloud compute instances set-machine-type imip-dev-vm \
  --machine-type=e2-small \
  --zone=us-central1-a
gcloud compute instances start imip-dev-vm --zone=us-central1-a
```
Cost drops from ~$140-180/mo to ~$15-20/mo.
