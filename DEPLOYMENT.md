# Production Deployment & Readiness Guide

This guide covers both **Free-Tier Deployment (no credit card)** and **VPS Docker Compose Deployment**.

---

## 0. Free-Tier Deployment (Hugging Face Spaces + Upstash + Vercel)

### A. Redis (Upstash — Optional, Free, No Card)
1. Create a free Redis database at [upstash.com](https://upstash.com) and copy the `rediss://...` URL.
   *(If you skip this, `backend/start-hf.sh` automatically starts an in-container `redis-server`.)*

### B. Backend on Hugging Face Spaces (2 vCPU / 16 GB RAM Free, No Card)
1. Create a new Space on [huggingface.co/new-space](https://huggingface.co/new-space):
   - **SDK**: `Docker` (Blank template)
   - **Visibility**: Private or Public
2. Push the `backend/` folder to your Space repo with:
   - `Dockerfile` ← copy from `backend/Dockerfile.hf`
   - `README.md` ← copy from `backend/HF_SPACE_README.md`
3. In **Space Settings → Variables and secrets**, add:
   - `SUPABASE_URL`
   - `SUPABASE_KEY`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `OPENAI_API_KEY`
   - `JWT_SECRET_KEY` (generate a random 32+ char secret)
   - `CORS_ORIGINS` (e.g. `https://your-app.vercel.app`)
   - `ENVIRONMENT=production`
   - *(Optional)* `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` (set all 3 to your Upstash `rediss://...` URL)
   - *(Optional)* `SENTRY_DSN`, `SLACK_WEBHOOK_URL`
4. Verify your Space URL: `https://<username>-<space-name>.hf.space/health` returns `{"status":"healthy",...}`.
   - Point UptimeRobot at `https://<username>-<space-name>.hf.space/health` every 5 minutes to keep the Space warm.

### C. Frontend on Vercel (Free Hobby Plan, No Card)
- Set **Root Directory** to `frontend` and `NEXT_PUBLIC_API_URL=https://<username>-<space-name>.hf.space`.

---

## 1. Backend Deployment to DigitalOcean (Task 4.2)

1. **Provision Droplet**: Ubuntu 24.04 LTS in Bangalore (`blr1`), 2 vCPU / 4 GB RAM, firewall allowing ports `22`, `80`, `443`.
2. **Install Docker & Compose**:
   ```bash
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER
   ```
3. **Clone & Configure Environment**:
   ```bash
   git clone <your-repo-url> /opt/freedom && cd /opt/freedom
   cp backend/.env.example backend/.env
   # Populate SUPABASE_URL, SUPABASE_KEY, SUPABASE_SERVICE_ROLE_KEY,
   # OPENAI_API_KEY, JWT_SECRET_KEY, CORS_ORIGINS, SENTRY_DSN,
   # SLACK_WEBHOOK_URL, FLOWER_USER, FLOWER_PASSWORD, LOG_FILE=/app/logs/app.log
   ```
4. **Obtain Let's Encrypt SSL Certificate** (update `ssl_certificate` paths in `nginx.conf` if using your domain name instead of `api`):
   ```bash
   mkdir -p certbot/conf certbot/www
   docker run --rm -p 80:80 \
     -v "$(pwd)/certbot/conf:/etc/letsencrypt" \
     -v "$(pwd)/certbot/www:/var/www/certbot" \
     certbot/certbot certonly --standalone -d api.yourdomain.com
   ```
5. **Start Production Stack**:
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
6. **Verify Health**:
   ```bash
   curl -fsS https://api.yourdomain.com/health
   docker compose -f docker-compose.prod.yml ps
   ```

---

## 2. Frontend Deployment to Vercel (Task 4.3)

1. Import the GitHub repository into Vercel with **Root Directory** set to `frontend`.
2. Configure environment variables:
   - `NEXT_PUBLIC_API_URL=https://api.yourdomain.com`
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `NEXT_PUBLIC_SENTRY_DSN` (optional)
3. Deploy to production and verify login, onboarding, `/leads`, `/leads/[id]`, and WebSocket progress updates.

---

## 3. Monitoring & Alerts (Task 4.4)

- **UptimeRobot**: Add an HTTPS monitor polling `https://api.yourdomain.com/health` every 5 minutes with email + Slack alerts.
- **Sentry**: Set `SENTRY_DSN` in `backend/.env` and `NEXT_PUBLIC_SENTRY_DSN` in Vercel.
- **Slack Critical Alerts**: Set `SLACK_WEBHOOK_URL` in `backend/.env` (used by `backend/app/utils/monitoring.py`).
- **Flower UI**: Running on `127.0.0.1:5555` inside `docker-compose.prod.yml`; tunnel via SSH when inspecting Celery queues:
  ```bash
  ssh -L 5555:127.0.0.1:5555 root@<droplet-ip>
  ```

---

## 4. System Integration & Production Readiness Checklists (Tasks 4.6 & 4.7)

- [ ] End-to-end flow: signup → workspace creation → business onboarding → enrichment → lead generation → CRM list/detail/bulk/CSV export.
- [ ] Multi-user workspace invite (`owner` only) and role isolation (`viewer` read-only).
- [ ] Scheduled lead generation via Celery Beat.
- [ ] Supabase automated daily backups enabled.
- [ ] Security check: HTTPS enforced, `JWT_SECRET_KEY` rotated, RLS enabled on all tables, rate limiting active, no `.env` committed.
- [ ] Monitor structured JSON logs (`docker compose -f docker-compose.prod.yml logs -f api worker`) for 24h post-launch.
