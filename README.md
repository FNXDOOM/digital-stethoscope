# Digital Stethoscope 2.0

> **Real-Time Acoustic Infrastructure Intelligence Platform for Water Pipeline Leak Detection**
>
> *Listen deeper. Detect earlier. Protect infrastructure.*

[![CI](https://github.com/tejaswinisa1/final_yr_proj_digital-stethoscope_2.0/actions/workflows/ci.yml/badge.svg)](./.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/)
[![Next.js](https://img.shields.io/badge/Next.js-15-black)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)](https://fastapi.tiangolo.com/)

---

## Overview

Digital Stethoscope 2.0 is a full-stack acoustic monitoring and leak detection application for pressurized water distribution networks. It combines:

- **Signal Processing & 78-Feature Extraction (`ml/`)** — DC removal, 4th-order Butterworth highpass filtering (10 Hz), z-score normalization, signal quality validation, FFT, Welch PSD, STFT spectrogram, autocorrelation, and `db4` wavelet subbands.
- **ML Inference & Severity Scoring (`services/inference/`)** — Multi-model inference (`LightGBM`, `SVM (RBF)`, `Random Forest`) paired with a deterministic acoustic severity engine (`critical`, `high`, `medium`, `low`, `normal`, scored `0–100`).
- **Real-Time IoT & Streaming Ingestion (`services/mqtt/`, `services/api/`)** — FastAPI backend with Mosquitto MQTT ingestion, bounded backpressure queue, automatic `AnomalyEvent` / `Alert` / `Incident` escalation, WebSocket live broadcasting, Qdrant vector similarity search, and PostgreSQL (Supabase) persistence with Alembic migrations.
- **Production Next.js 15 Dashboard (`apps/web/`)** — Operations Command Center, Acoustic Readings & Severity Monitor, Interactive ReactFlow Pipeline Network Twin, Live Acoustic Laboratory, Device & MQTT Stream Management, Incident Workflow, and JWT Authentication.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│  EDGE / TELEMETRY LAYER                                              │
│  Acoustic Nodes (ESP32 + ADC / Dataset Replay Streamer) → MQTT       │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ Mosquitto MQTT (:1883)
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  BACKEND — FastAPI (`services/api/`)                                 │
│  • DSP Engine & 78D Feature Extractor (`ml/`)                        │
│  • Multi-Model Inference & Severity Engine (`services/inference/`)   │
│  • PostgreSQL + Alembic (`database/`, 32+ tables)                    │
│  • Qdrant Vector Search (`services/acoustic_memory/`, 78D cosine)    │
│  • JWT Authentication (`/api/v1/auth/*`) & WebSocket (`/api/v1/ws`)  │
│  • Prometheus `/metrics`                                             │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ HTTP / WebSocket
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  FRONTEND — Next.js 15 App Router (`apps/web/`)                      │
│  TypeScript · Tailwind CSS · shadcn/ui · ReactFlow · ECharts         │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Core Application Routes

| Route | Description |
|-------|-------------|
| `/overview` | Operations Command Center — live KPIs, severity distribution, recent readings, pipeline health, alerts, and open incidents |
| `/readings` | Acoustic Readings & Severity Monitor — filterable readings table, severity scores (`0–100`), DSP quality metrics, and incident escalation |
| `/acoustic-lab` | Live Acoustic Laboratory — upload WAV/FLAC files for waveform, FFT, Welch PSD, 78D features, multi-model consensus, severity assessment, and Qdrant similarity search |
| `/pipeline-network` | Interactive ReactFlow Pipeline Network Twin — create pipelines/segments, drag & save topology, attach sensors, and inspect live per-segment severity |
| `/devices` | Device Management & MQTT Dataset Replay Streamer — register devices, assign segments, monitor heartbeats/signal quality, and stream acoustic windows |
| `/incidents` | Incident Management — track, assign, investigate, and resolve suspected leak incidents |
| `/intelligence/leak-detection` | Leak probability, classification outputs, and severity scores across processed recordings |
| `/intelligence/acoustic-memory` | Qdrant cosine-similarity search across acoustic feature vectors |
| `/intelligence/explainability` | Model feature importance, SHAP importance, and ablation results |
| `/analytics` | Aggregated operational KPIs and model leaderboard |
| `/system/health` | Service health checks (API, PostgreSQL, DSP, ML inference, Qdrant, MQTT, WebSocket) |
| `/sign-in` & `/sign-up` | Operator JWT authentication |

---

## Repository Structure

```
├── apps/web/               Next.js 15 frontend (App Router, ReactFlow, ECharts, Vitest, Playwright)
├── configs/                DSP and feature extraction JSON configs
├── database/               SQLAlchemy ORM models, Alembic migrations, and database seeds
├── docs/                   Setup guide
├── infra/                  Mosquitto, Prometheus, and Grafana configurations
├── ml/                     AcousticSignal model, preprocessing pipeline, and 78D feature extractors
├── pipeline/               Dataset discovery, quality audit, and leakage-safe partitioning CLI
├── scripts/                Operational feature extraction, ML training, and MQTT verification scripts
├── services/
│   ├── acoustic_memory/    Qdrant vector indexer and similarity search
│   ├── api/                FastAPI application, routers, repositories, and WebSocket manager
│   ├── core/               Settings, JWT security, Prometheus metrics, and storage client
│   ├── inference/          Model registry and multi-factor severity engine
│   └── mqtt/               Mosquitto client, bounded ingestion worker, and replay publisher
├── tests/                  Pytest backend, DSP, pipeline, Qdrant, and MQTT test suites
├── .env.example            Backend environment template (no secrets)
├── alembic.ini             Alembic migration config
├── docker-compose.yml      Full stack Compose setup (API, Web, Mosquitto, Qdrant, Prometheus, Grafana)
├── Dockerfile              Backend container image
└── requirements-pipeline.txt
```

---

## Quick Start

### Prerequisites
- Python 3.12+ (`libsndfile1` on Linux)
- Node.js 20+
- PostgreSQL (e.g., Supabase)
- Docker (for Mosquitto MQTT and Qdrant)

### 1. Environment Setup

Copy the example environment files and populate your own credentials (never commit `.env` or `.env.local`):

```powershell
Copy-Item .env.example .env
Copy-Item apps/web/.env.local.example apps/web/.env.local
```

### 2. Infrastructure Services (Qdrant & Mosquitto)

```powershell
docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant:latest
docker run -d --name mosquitto -p 1883:1883 eclipse-mosquitto:2
```

### 3. Backend

```powershell
pip install -r requirements-pipeline.txt
pip install fastapi "uvicorn[standard]" sqlalchemy alembic psycopg2-binary pydantic pydantic-settings python-multipart python-dotenv "python-jose[cryptography]" "passlib[bcrypt]" supabase qdrant-client paho-mqtt websockets joblib prometheus-client lightgbm xgboost scikit-learn

# Apply database schema migrations and seed roles, org, models, and starter pipeline
alembic upgrade head
python -m database.seeds.seed

# Start FastAPI server
python -m uvicorn services.api.main:app --host 0.0.0.0 --port 8000
```

API documentation is available at `http://localhost:8000/docs`.

### 4. Frontend

```powershell
cd apps/web
npm install
npm run dev
# Or for production:
npm run build
npm run start
```

Open `http://localhost:3000`.

### 5. Docker Compose (Full Stack)

```powershell
docker compose up --build
```

---

## Testing

```powershell
# Python backend, DSP, pipeline, Qdrant & MQTT tests
python -m pytest tests/ -q --tb=short

# Frontend unit & contract tests (Vitest)
cd apps/web && npm test -- --run

# Frontend TypeScript check & production build
cd apps/web && npx tsc --noEmit && npm run build

# End-to-end Playwright suite (with backend & frontend running)
cd apps/web && npx playwright test --project=chromium
```

---

## Security Notes

- `.env`, `.env.local`, and `configs/.auth_credentials.json` are gitignored and must never be committed.
- Protected endpoints (`POST /api/v1/recordings`, `POST /api/v1/incidents`, `PATCH /api/v1/incidents/{id}`, `POST /api/v1/alerts/{id}/acknowledge`, `GET /api/v1/notifications`) require a valid Bearer JWT issued via `/api/v1/auth/login`, `/api/v1/auth/register`, or Supabase Auth.
