# KampuShop O2O (KSO) — Production VPS & Cloud Deployment Guide

This guide deploys KampuShop O2O onto a fresh **Ubuntu 22.04 / 24.04 LTS** VPS (DigitalOcean, Hetzner, AWS Lightsail, GCP, Azure, or on-premise Linux) with **TLS 1.3**, **HSTS**, **Let's Encrypt auto-renewal**, **PostgreSQL 16 automated backups**, and **Telegram Mini App** support.

---

## 1. Server Sizing & DNS Prerequisites

| Workload | Minimum VPS | Recommended Production |
|---|---|---|
| CPU / RAM | 2 vCPU / 4 GB RAM | 4 vCPU / 8 GB RAM |
| Disk | 40 GB NVMe SSD | 80+ GB NVMe SSD |
| OS | Ubuntu 22.04 or 24.04 LTS | Ubuntu 24.04 LTS |

Point two **DNS `A` records** to your VPS public IPv4 address before running Certbot:
- `shop.yourdomain.com` → `<VPS_IP>` (Public Storefront & Telegram Mini App)
- `admin.yourdomain.com` → `<VPS_IP>` (Staff & Super Admin Portal)

---

## 2. Server Hardening & Docker Installation

```bash
# Update packages and install Docker Engine + Compose plugin
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install -y ca-certificates curl gnupg ufw fail2ban openssl

curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker

# Firewall: allow SSH, HTTP (ACME redirect), and HTTPS only
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable
sudo systemctl enable --now fail2ban
```

---

## 3. Clone Repository & Generate Production Secrets

```bash
git clone https://github.com/chanpanithkong/O2OP.git /opt/kampushop
cd /opt/kampushop

chmod +x deploy/generate-prod-env.sh deploy/init-letsencrypt.sh
./deploy/generate-prod-env.sh https://shop.yourdomain.com
```

> **CRITICAL:** Save `DATA_KEY` and `INITIAL_ADMIN_PASSWORD` printed by `generate-prod-env.sh` into your password manager. Never change `DATA_KEY` after going live, or encrypted phone numbers / QR tokens / partner credentials will become unreadable.

---

## 4. Bootstrap SSL/TLS 1.3 & Launch Production Stack

```bash
./deploy/init-letsencrypt.sh shop.yourdomain.com admin.yourdomain.com ops@yourdomain.com
```

This script automatically:
1. Configures `nginx/nginx.prod.conf` with your `shop.` and `admin.` domains.
2. Builds and starts all core services (`postgres`, `redis`, `minio`, `backend`, `worker`, `pg_backup`, `frontend_web`, `frontend_admin`).
3. Runs `alembic upgrade head` (including PostgreSQL Row-Level Security policies).
4. Obtains a dual-domain Let's Encrypt certificate and starts **Nginx (TLS 1.3 + HSTS)** plus the **Certbot 12-hour auto-renewal container**.

Add a weekly cron job so Nginx reloads renewed certificates cleanly with zero downtime:
```bash
(crontab -l 2>/dev/null; echo "0 4 * * 1 cd /opt/kampushop && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T nginx nginx -s reload") | crontab -
```

Verify live endpoints:
```bash
curl -fsS https://shop.yourdomain.com/health/ready
curl -fsSI https://shop.yourdomain.com | grep -i strict-transport-security
```

---

## 5. Connect Live Partners (Telegram, KHQR, SMS)

1. **Super Admin Login**: Open `https://admin.yourdomain.com/login` with username `admin` and the generated `INITIAL_ADMIN_PASSWORD`, then enable 2FA / change password immediately.
2. **Partner Integrations**: Go to **Settings → Partner Integrations** to enter encrypted production credentials for:
   - **Bakong / ABA PayWay KHQR** (Merchant ID, Receiver Account, Callback Secret)
   - **SMS OTP Gateway** (PlasGate Cambodia or Twilio API Key + Sender ID)
   - **External Courier Webhook**
3. **Telegram Bot & Mini App**:
   - Create a bot in `@BotFather` (`/newbot`) and create a Mini App (`/newapp`) pointing to `https://shop.yourdomain.com`.
   - Add `TELEGRAM_BOT_TOKEN=<your_token>` to `/opt/kampushop/.env` and restart backend:
     ```bash
     docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d backend
     ```
   - Open `https://admin.yourdomain.com/telegram`, enter `https://shop.yourdomain.com`, and click **Register Live Webhook & Mini App**.

---

## 6. Routine Operations: Updates & Backup Restore Drill

### Rolling Update
```bash
cd /opt/kampushop
git pull origin main
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T backend python -m alembic upgrade head
```

### Restore a Daily PostgreSQL Backup (`.dump.gz`)
Backups are created daily in the `pg_backups` volume (14-day retention) and downloadable from **Settings → System & Backups**:
```bash
# List available backups
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec pg_backup ls -lh /backups

# Restore a specific archive
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T postgres sh -c \
  'gunzip -c /backups/kampushop_prod_YYYYMMDD_HHMMSS.dump.gz | pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists'
```
