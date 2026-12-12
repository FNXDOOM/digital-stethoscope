"""
Digital Stethoscope 2.0 — Main FastAPI application.

Assembles all routers:
  - Existing DSP endpoints (preserved from dsp_service.py)
  - Recording ingestion + persistence
  - Model registry + inference
  - Datasets, devices, pipelines
  - Incidents, alerts, notifications
  - System health, metrics, research artifacts
  - WebSocket events
"""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from services.api.websocket.manager import manager as ws_manager
from services.core.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    # Log model registry state & ensure DB rows exist
    try:
        from services.inference.model_registry import get_registry
        from services.inference.severity import ensure_models_registered
        from database.engine import SessionLocal
        reg = get_registry()
        logger.info("ML models loaded: %d (primary=%s)", len(reg.list_models()), reg.get_primary_algorithm())
        db = SessionLocal()
        try:
            ensure_models_registered(db)
        finally:
            db.close()
    except Exception as exc:
        logger.warning("Model registry unavailable: %s", exc)
    # Start MQTT ingestion service
    try:
        from services.mqtt.ingestion import ingestion_service
        ok = ingestion_service.start()
        logger.info("MQTT ingestion service: %s", "started" if ok else "unavailable (no broker)")
    except Exception as exc:
        logger.warning("MQTT ingestion init failed: %s", exc)
    yield
    logger.info("Shutting down")
    try:
        from services.mqtt.ingestion import ingestion_service
        ingestion_service.stop()
    except Exception:
        pass


app = FastAPI(
    title="Digital Stethoscope 2.0 — Acoustic Infrastructure Intelligence API",
    version=settings.app_version,
    description="Production API for water pipeline leak detection, DSP, ML inference, and research artifacts.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request timing middleware ──────────────────────────────────────────────────

@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    request.state.request_id = request_id
    t0 = time.perf_counter()

    # Prometheus: label by coarse endpoint group to keep cardinality bounded
    path = request.url.path
    if "/signals/" in path or "/recordings/" in path:
        grp = "recordings"
    elif "/models" in path:
        grp = "models"
    elif "/system" in path:
        grp = "system"
    elif "/mqtt" in path:
        grp = "mqtt"
    elif "/datasets" in path:
        grp = "datasets"
    elif "/incidents" in path or "/alerts" in path:
        grp = "incidents"
    elif "/acoustic-memory" in path:
        grp = "acoustic_memory"
    else:
        grp = "other"

    from services.core.metrics import (
        active_requests, http_request_duration_seconds,
        http_requests_total, http_errors_total,
    )
    active_requests.inc()
    try:
        response = await call_next(request)
        elapsed = time.perf_counter() - t0
        http_requests_total.labels(
            method=request.method, endpoint_group=grp,
            status_code=str(response.status_code),
        ).inc()
        http_request_duration_seconds.labels(
            method=request.method, endpoint_group=grp,
        ).observe(elapsed)
        if response.status_code >= 400:
            http_errors_total.labels(endpoint_group=grp).inc()
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-Ms"] = f"{elapsed * 1000:.1f}"
        return response
    finally:
        active_requests.dec()


# ── Include existing DSP endpoints (preserved) ────────────────────────────────

try:
    from services.api.dsp_service import app as _dsp_app
    # Mount existing DSP routes onto this app
    for route in _dsp_app.routes:
        if route not in app.routes:
            app.router.routes.append(route)
    logger.info("DSP endpoints mounted: %d routes", len(_dsp_app.routes))
except Exception as exc:
    logger.warning("Could not mount legacy DSP service: %s", exc)


# ── New production routers ────────────────────────────────────────────────────

from services.api.routers.recordings import router as recordings_router
from services.api.routers.models_router import router as models_router
from services.api.routers.incidents_router import router as incidents_router
from services.api.routers.datasets_router import router as datasets_router
from services.api.routers.devices_router import router as devices_router
from services.api.routers.system_router import router as system_router
from services.api.routers.acoustic_memory_router import router as acoustic_memory_router
from services.api.routers.mqtt_router import router as mqtt_router
from services.api.routers.readings_router import router as readings_router
from services.api.routers.auth_router import router as auth_router

app.include_router(recordings_router)
app.include_router(models_router)
app.include_router(incidents_router)
app.include_router(datasets_router)
app.include_router(devices_router)
app.include_router(system_router)
app.include_router(acoustic_memory_router)
app.include_router(mqtt_router)
app.include_router(readings_router)
app.include_router(auth_router)


# ── WebSocket endpoint ────────────────────────────────────────────────────────

@app.websocket("/api/v1/ws")
async def websocket_endpoint(ws: WebSocket):
    connection_id = str(uuid.uuid4())[:8]
    organization_id: str | None = ws.query_params.get("org")

    await ws_manager.connect(connection_id, ws, organization_id)
    await ws.send_text('{"type":"connected","connection_id":"' + connection_id + '"}')

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = __import__("json").loads(raw)
            except ValueError:
                await ws.send_text('{"type":"error","detail":"invalid json"}')
                continue

            mtype = msg.get("type", "")
            if mtype == "subscribe":
                for ev in msg.get("events", []):
                    await ws_manager.subscribe(connection_id, ev)
                await ws.send_text(f'{{"type":"subscribed","events":{msg.get("events", [])}}}')
            elif mtype == "unsubscribe":
                for ev in msg.get("events", []):
                    await ws_manager.unsubscribe(connection_id, ev)
            elif mtype == "ping":
                await ws.send_text('{"type":"pong"}')
            else:
                await ws.send_text(f'{{"type":"error","detail":"unknown type: {mtype}"}}')

    except WebSocketDisconnect:
        ws_manager.disconnect(connection_id)
    except Exception as exc:
        logger.warning("WS error: %s", exc)
        ws_manager.disconnect(connection_id)


# ── Root ───────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/system/health",
        "websocket": "/api/v1/ws",
        "metrics": "/metrics",
    }


@app.get("/metrics")
def prometheus_metrics():
    """Prometheus scrape endpoint. Protect with network-level auth in production."""
    from fastapi.responses import Response
    from services.core.metrics import metrics_response
    data, content_type = metrics_response()
    return Response(content=data, media_type=content_type)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
