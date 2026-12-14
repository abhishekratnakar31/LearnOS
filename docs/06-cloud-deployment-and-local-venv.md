# 06 — Cloud Deployment Options & Local `.venv` Guide

## 1. Running Locally Without Docker (`.venv` + Local PostgreSQL + `npm run dev`)

If Docker Desktop is unavailable or you prefer running directly in your Python `.venv`:

### Prerequisites
- Local PostgreSQL running on port `5432` with database `learnos` and user `learnos` (matching `DATABASE_URL` in `learnos/.env`).
  If not created yet, run once:
  ```bash
  psql postgres -c "CREATE USER learnos WITH PASSWORD 'learnos_dev_password';"
  psql postgres -c "CREATE DATABASE learnos OWNER learnos;"
  ```
- Python virtualenv at `learnos/backend/.venv`.
- Node.js dependencies installed in `learnos/frontend/node_modules`.

### Start Backend (Terminal 1)
```bash
cd /Users/abhishekratnakar/LearnOS/learnos/backend
set -a && source ../.env && set +a
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Start Frontend (Terminal 2)
```bash
cd /Users/abhishekratnakar/LearnOS/learnos/frontend
npm run dev
```

Open `http://localhost:3000` (API docs at `http://localhost:8000/api/docs`).

---

## 2. Cloud Hosting Options (For Production Later)

### Option A: Oracle Cloud "Always Free" ARM VM *(Best \$0 24/7 Option)*
- **Resources:** Up to 4 ARM Ampere OCPUs, 24 GB RAM, 200 GB storage (`VM.Standard.A1.Flex`).
- **Pros:** Runs your existing `docker-compose.yml` 24/7 with zero sleep/throttling for `APScheduler` cron jobs and background scraping.
- **Setup:**
  1. Provision Ubuntu ARM VM and open ports `80` and `443` in VCN Security List.
  2. Install Docker + Docker Compose, clone repo, add production `.env`.
  3. Run `docker compose up -d --build` behind **Caddy** or **Nginx** for automatic HTTPS.

### Option B: Split Managed Stack *(Easiest Zero-Ops)*
- **Frontend:** **Vercel** (Free Hobby tier; set `BACKEND_INTERNAL_URL` to your backend URL).
- **Database:** **Neon** or **Supabase** (Free managed PostgreSQL + built-in `pgvector` support).
- **Backend:** **Railway** (~\$5/mo) or **Render** (Starter \$7/mo for always-on background workers/cron; free tier sleeps after 15 min idle).

### Option C: Google Cloud (GCP)
- **Compute Engine `e2-micro`:** 1 GB RAM is too small for Next.js + FastAPI + Postgres together.
- **Cloud Run + Neon/Supabase:** Scales well, but requires **"CPU always allocated"** (or moving background jobs to **Cloud Tasks / Redis + Celery**) so `BackgroundTasks` and `APScheduler` don't freeze after HTTP responses finish.

---

## 3. Production Security Checklist (Before Going Live)
- Set `AUTH_DISABLED=false` in `.env`
- Set `COOKIE_SECURE=true` (requires HTTPS)
- Replace `SECRET_KEY` with a strong random 64-char secret
- Set `CORS_ORIGINS` to your exact production frontend domain
- Use managed PostgreSQL (`pgvector` enabled when adding cross-subject AI Tutor)

