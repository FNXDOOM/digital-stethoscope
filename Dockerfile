# ── Digital Stethoscope 2.0 — Backend (multi-stage) ──────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libsndfile1 git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-pipeline.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-pipeline.txt && \
    pip install --no-cache-dir --prefix=/install \
    fastapi>=0.115 "uvicorn[standard]>=0.32" sqlalchemy>=2.0 alembic>=1.20 \
    psycopg2-binary>=2.9 "pydantic>=2.14" "pydantic-settings>=2.0" \
    python-multipart>=0.0.20 python-dotenv>=1.0 \
    "python-jose[cryptography]>=3.5" "passlib[bcrypt]>=1.9" \
    supabase>=2.3 "qdrant-client>=1.9" paho-mqtt>=2.0 \
    websockets>=13 joblib>=1.4 prometheus-client>=0.21 \
    lightgbm>=4.0 xgboost>=2.0 torch>=2.0 shap>=0.4

# ── Runtime ───────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system ds2 && adduser --system --ingroup ds2 ds2

COPY --from=builder /install /usr/local
COPY --chown=ds2:ds2 . .

# Remove development-only files
RUN rm -rf .env .env.local tests/ datasets/raw/ results/ \
    .pytest_cache/ .vscode/ apps/web/node_modules/ apps/web/.next/

USER ds2
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/system/health', timeout=8)"

CMD ["python", "-m", "uvicorn", "services.api.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--timeout-keep-alive", "30"]
