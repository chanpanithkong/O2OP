#!/usr/bin/env bash
# Generate a hardened production .env file with cryptographically strong random secrets.
# Usage: ./deploy/generate-prod-env.sh https://shop.yourdomain.com
set -euo pipefail

PUBLIC_URL="${1:-https://shop.yourdomain.com}"

if [ -f .env ]; then
  echo "ERROR: .env already exists. Back it up or remove it before regenerating (never overwrite DATA_KEY in production!)."
  exit 1
fi

rand_hex() { openssl rand -hex "$1"; }
rand_b64() { openssl rand -base64 "$1" | tr -d '\n/+=' | head -c "$1"; }

POSTGRES_PASSWORD="$(rand_hex 24)"
MINIO_ROOT_PASSWORD="$(rand_hex 24)"
JWT_SECRET_KEY="$(rand_b64 48)"
DATA_KEY="$(rand_b64 48)"
TELEGRAM_WEBHOOK_SECRET="$(rand_hex 24)"
INITIAL_ADMIN_PASSWORD="Kso!$(rand_b64 16)9"

cat > .env <<EOF
# KampuShop O2O (KSO) Production Environment
ENVIRONMENT=production
TZ=Asia/Phnom_Penh
BACKEND_WORKERS=2

# PostgreSQL 16
POSTGRES_DB=kampushop_prod
POSTGRES_USER=kampushop_app
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}

# MinIO Object Storage
MINIO_ROOT_USER=kampushop_minio
MINIO_ROOT_PASSWORD=${MINIO_ROOT_PASSWORD}

# Security & Encryption Keys (KEEP DATA_KEY BACKED UP SECURELY — NEVER ROTATE WITHOUT RE-ENCRYPTION)
JWT_SECRET_KEY=${JWT_SECRET_KEY}
DATA_KEY=${DATA_KEY}
INITIAL_ADMIN_PASSWORD=${INITIAL_ADMIN_PASSWORD}

# Public Storefront URL (used in QR codes & Telegram Mini App)
PUBLIC_URL=${PUBLIC_URL}
NEXT_PUBLIC_API_URL=/api/v1

# Telegram Bot & Partner Integrations (fill in when connecting live providers)
TELEGRAM_BOT_TOKEN=
TELEGRAM_WEBHOOK_SECRET=${TELEGRAM_WEBHOOK_SECRET}
SMS_PROVIDER=
EOF

chmod 600 .env
echo "Created hardened .env (chmod 600)."
echo "Initial Super Admin credentials -> username: admin | password: ${INITIAL_ADMIN_PASSWORD}"
echo "IMPORTANT: Store DATA_KEY and INITIAL_ADMIN_PASSWORD in your password manager now."
