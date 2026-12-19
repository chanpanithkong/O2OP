#!/usr/bin/env bash
# Bootstrap Let's Encrypt TLS 1.3 certificates for KampuShop O2O (shop + admin domains).
# Usage: ./deploy/init-letsencrypt.sh shop.yourdomain.com admin.yourdomain.com ops@yourdomain.com
set -euo pipefail

if [ "$#" -lt 3 ]; then
  echo "Usage: $0 <SHOP_DOMAIN> <ADMIN_DOMAIN> <EMAIL>"
  exit 1
fi

SHOP_DOMAIN="$1"
ADMIN_DOMAIN="$2"
EMAIL="$3"

echo "[1/5] Configuring nginx/nginx.prod.conf for ${SHOP_DOMAIN} and ${ADMIN_DOMAIN}..."
sed -i.bak "s/SHOP_DOMAIN/${SHOP_DOMAIN}/g; s/ADMIN_DOMAIN/${ADMIN_DOMAIN}/g" nginx/nginx.prod.conf
rm -f nginx/nginx.prod.conf.bak

echo "[2/5] Starting core services (postgres, redis, minio, backend, worker, frontends)..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build postgres redis minio backend worker pg_backup frontend_web frontend_admin

echo "[3/5] Running Alembic database migrations..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T backend python -m alembic upgrade head

echo "[4/5] Requesting Let's Encrypt certificate via standalone/webroot challenge..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm --service-ports --entrypoint "\
  certbot certonly --standalone \
    --email ${EMAIL} \
    --agree-tos --no-eff-email \
    -d ${SHOP_DOMAIN} -d ${ADMIN_DOMAIN}" certbot

echo "[5/5] Starting Nginx (TLS 1.3 + HSTS) and Certbot auto-renewal daemon..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d nginx certbot

echo ""
echo "Deployment complete!"
echo "  Storefront : https://${SHOP_DOMAIN}"
echo "  Admin      : https://${ADMIN_DOMAIN}/login"
echo "  Health     : https://${SHOP_DOMAIN}/health/ready"
echo ""
echo "Optional: Add a weekly Nginx reload cron to pick up renewed certs:"
echo "  0 4 * * 1 cd $(pwd) && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T nginx nginx -s reload"
