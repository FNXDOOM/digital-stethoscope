# Digital Stethoscope 2.0 — Setup Guide

## Prerequisites

- Python 3.12+ (with `libsndfile1` on Linux)
- Node.js 20+
- A Supabase project (free tier supported)

## 1. Backend

```powershell
# Install Python dependencies
pip install -r requirements-pipeline.txt
pip install fastapi uvicorn[standard] sqlalchemy alembic psycopg2-binary `
    pydantic pydantic-settings python-multipart python-dotenv `
    python-jose[cryptography] passlib[bcrypt] `
    supabase qdrant-client paho-mqtt websockets joblib

# Configure environment (credentials already in .env)
# .env contains: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, DATABASE_URL, JWT_SECRET

# Run database migrations (32 tables)
alembic upgrade head

# Seed reference data (roles, datasets, default org)
python -m database.seeds.seed

# Start the API
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload
```

The API is now at `http://127.0.0.1:8000` with interactive docs at `/docs`.

## 2. Frontend

```powershell
cd apps/web
npm install

# Configure environment (already in .env.local)
# NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY, NEXT_PUBLIC_API_URL

npm run dev        # development
npm run build      # production build
npm run start      # production server
npm test           # Vitest unit tests
```

## 3. Where to insert credentials

| File | Variables | Notes |
|------|-----------|-------|
| `.env` (root) | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, `DATABASE_URL`, `JWT_SECRET`, `MQTT_*` | Server-side only. Never commit. |
| `apps/web/.env.local` | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL` | Publishable key only — safe for the browser. NEVER put `sb_secret_` keys here. |

Get the values from Supabase → Project Settings → API:
- **Project URL** → `SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL`
- **publishable (anon) key** → `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- **secret (service-role) key** → `SUPABASE_SERVICE_ROLE_KEY` (backend only)
- Database → Connection string (Session pooler) → `DATABASE_URL`
- API → JWT Secret → `JWT_SECRET`

## 4. JWT Secret for auth

The FastAPI backend verifies Supabase-issued JWTs. Set `JWT_SECRET` in `.env`
to your project's JWT secret (Supabase → Project Settings → API → JWT Secret).

To test authenticated flows, sign in via the frontend (Supabase Auth) and the
frontend sends the access token as `Authorization: Bearer <token>`.

## 5. Docker (optional, includes Qdrant + Redis)

```powershell
docker compose up --build
```

Services:
- `api` — FastAPI backend on :8000
- `web` — Next.js frontend on :3000
- `qdrant` — vector DB on :6333
- `redis` — cache/queue on :6379

Supabase (Postgres, Auth, Storage) is external and referenced via `.env`.

## 6. Database migrations

```powershell
alembic revision --autogenerate -m "describe_change"   # new migration
alembic upgrade head                                    # apply
alembic downgrade -1                                    # rollback one
```

Connection is via the Supabase session pooler. The `%` in URL-encoded
passwords is handled by Alembic env.py automatically.

## 7. Verification checklist

- `GET /api/v1/system/health` → `{"status":"healthy","services":{"postgresql":"healthy",...}}`
- `GET /api/v1/models` → 3 trained models with real metrics
- `GET /api/v1/datasets/statistics` → actual recording counts
- `POST /api/v1/signals/upload` (WAV file) → returns recording_id
- `GET /api/v1/signals/{id}/waveform|spectrum|psd|spectrogram|features` → real DSP output

## 8. Troubleshooting

| Symptom | Fix |
|---------|-----|
| `can't load symbol sf_open` | Install `libsndfile1` (Linux) or run on Windows/macOS |
| `connection refused :8000` | API not started; check uvicorn logs |
| 401 on all requests | Missing/invalid `Authorization: Bearer` token; verify `JWT_SECRET` |
| Alembic `invalid interpolation syntax` | Already handled — env.py escapes `%` |
| Supabase storage 403 | Bucket missing or wrong service key; run `python -c "from services.core.supabase_client import ensure_buckets; ensure_buckets()"` |
| Frontend build type errors | Run `npm run build` after pulling; TS strict mode is enabled |
