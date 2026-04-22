#!/bin/bash
# VM startup script — runs once on first boot
# Installs Docker, clones repo, reads secrets from GCP Secret Manager,
# creates .env, starts Docker Compose stack, runs Alembic migrations.
set -euo pipefail
exec > /var/log/imip-startup.log 2>&1

PROJECT_ID="your-gcp-project-id"
REPO="https://github.com/Markus864/Industrial-Maintenance-Intelligence-Platform.git"
APP_DIR="/opt/imip/app"
DB_IP="CLOUD_SQL_PRIVATE_IP"
DB_NAME="imip_dev"
DB_USER="imip_user"

# ---- Install Docker ----
apt-get update -y
apt-get install -y ca-certificates curl gnupg git python3-pip

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list

apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

systemctl enable docker
systemctl start docker

# ---- Install gcloud SDK (for secret access) ----
if ! command -v gcloud &>/dev/null; then
  curl -sSL https://sdk.cloud.google.com | bash -s -- --disable-prompts --install-dir=/usr/local/lib
  ln -sf /usr/local/lib/google-cloud-sdk/bin/gcloud /usr/local/bin/gcloud
fi

# ---- Clone repo ----
useradd -m -s /bin/bash -G docker imip || true
mkdir -p /opt/imip
if [ ! -d "$APP_DIR/.git" ]; then
  git clone "$REPO" "$APP_DIR"
else
  git -C "$APP_DIR" pull origin master
fi
chown -R imip:imip /opt/imip

# ---- Read secrets from Secret Manager ----
JWT_SECRET=$(gcloud secrets versions access latest \
  --secret=imip-dev-jwt-secret-key --project="$PROJECT_ID" 2>/dev/null || echo "")
EDGE_API_KEY=$(gcloud secrets versions access latest \
  --secret=imip-dev-edge-api-key --project="$PROJECT_ID" 2>/dev/null || echo "")
DB_PASSWORD=$(gcloud secrets versions access latest \
  --secret=imip-dev-db-password --project="$PROJECT_ID" 2>/dev/null || echo "")

# ---- Write .env ----
cat > "$APP_DIR/.env" <<EOF
APP_ENV=development
APP_DEBUG=true
APP_SECRET_KEY=${JWT_SECRET}
LOG_LEVEL=INFO

DATABASE_HOST=${DB_IP}
DATABASE_PORT=5432
DATABASE_NAME=${DB_NAME}
DATABASE_USER=${DB_USER}
DATABASE_PASSWORD=${DB_PASSWORD}
DATABASE_URL=postgresql+asyncpg://${DB_USER}:${DB_PASSWORD}@${DB_IP}:5432/${DB_NAME}

REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
REDIS_PASSWORD=changeme

JWT_SECRET_KEY=${JWT_SECRET}
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=240

EDGE_API_KEY=${EDGE_API_KEY}

ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-sonnet-4-20250514

EMAINT_API_BASE_URL=https://api.emaint.com/v1
EMAINT_API_KEY=
EMAINT_SANDBOX_MODE=true

GCP_PROJECT_ID=${PROJECT_ID}
GCP_REGION=us-central1
GCP_STORAGE_BUCKET=${PROJECT_ID}-imip-documents-dev
DOCUMENT_STORAGE_BACKEND=local
DOCUMENT_STORAGE_PATH=/data/documents

CORS_ORIGINS=http://localhost:3000
EOF

chown imip:imip "$APP_DIR/.env"
chmod 600 "$APP_DIR/.env"

# ---- Start Docker Compose stack ----
cd "$APP_DIR"
docker compose -f docker-compose.yml -f docker-compose.dev.yml pull || true
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build

# ---- Wait for API to be healthy then run migrations + seed ----
echo "Waiting for API container..."
for i in $(seq 1 30); do
  if docker compose exec -T api curl -sf http://localhost:8000/health &>/dev/null; then
    break
  fi
  sleep 5
done

docker compose exec -T api alembic -c /app/../../../database/alembic.ini upgrade head || \
  docker compose exec -T api sh -c "cd /app && alembic -c ../../database/alembic.ini upgrade head" || true

# Seed assets
PGPASSWORD="${DB_PASSWORD}" docker run --rm \
  -e PGPASSWORD="${DB_PASSWORD}" \
  postgres:15-alpine \
  psql -h "${DB_IP}" -U "${DB_USER}" -d "${DB_NAME}" \
  -c "INSERT INTO assets (emaint_asset_id, name, description, location, plc_ip_address, plc_rack, plc_slot)
      VALUES ('MACHINE-001','Demo PLC — CPU 319-3 PN/DP','Siemens S7-300 6ES7-318-3EL00-0AB0','Plant Floor',
              '192.168.1.100',0,2)
      ON CONFLICT (emaint_asset_id) DO NOTHING;" || true

echo "IMIP startup complete — $(date)"
