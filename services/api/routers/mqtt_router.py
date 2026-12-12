"""MQTT status, ingestion health, and replay control endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel

from services.core.security import get_current_user
from database.models import User

router = APIRouter(prefix="/api/v1/mqtt", tags=["mqtt"])


@router.get("/health")
def mqtt_health():
    from services.mqtt.ingestion import ingestion_service
    return ingestion_service.health()


@router.get("/failures")
def recent_failures(n: int = 20):
    from services.mqtt.ingestion import ingestion_service
    return {"failures": ingestion_service.recent_failures(n)}


# ── Replay harness ───────────────────────────────────────────────────────────

class ReplayConfig(BaseModel):
    n_devices: int = 1
    speed: float = 1.0
    seed: int = 42
    per_device_recordings: int = 3
    random_order: bool = False


_harness = None  # module-level, single instance per process


@router.post("/replay/start")
def start_replay(cfg: ReplayConfig, background_tasks: BackgroundTasks):
    """Start virtual-device dataset replay. All messages are dataset_replay mode."""
    global _harness
    if _harness is not None:
        raise HTTPException(409, "Replay already running. POST /replay/stop first.")
    if cfg.n_devices < 1 or cfg.n_devices > 50:
        raise HTTPException(422, "n_devices must be 1–50.")

    from services.mqtt.replay_publisher import ReplayHarness

    def _start():
        global _harness
        _harness = ReplayHarness(
            n_devices=cfg.n_devices,
            speed=cfg.speed,
            seed=cfg.seed,
            per_device_recordings=cfg.per_device_recordings,
            random_order=cfg.random_order,
        )
        try:
            _harness.start()
        except Exception as exc:
            _harness = None
            raise

    background_tasks.add_task(_start)
    return {
        "status": "starting",
        "config": cfg.model_dump(),
        "note": "All messages carry operating_mode=dataset_replay. Not physical-device data.",
    }


@router.post("/replay/stop")
def stop_replay():
    global _harness
    if _harness is None:
        raise HTTPException(404, "No replay running.")
    stats = _harness.stats
    _harness.stop()
    _harness = None
    return {"status": "stopped", "stats": stats}


@router.get("/replay/status")
def replay_status():
    if _harness is None:
        return {"running": False}
    return {"running": True, "stats": _harness.stats}


@router.get("/topics")
def topic_schema():
    """Return the versioned topic architecture documentation."""
    from services.core.config import get_settings
    p = get_settings().mqtt_topic_prefix
    v = "v1"
    return {
        "prefix": p,
        "version": v,
        "topics": {
            f"{p}/{v}/devices/{{device_id}}/telemetry":     "Signal metadata envelope",
            f"{p}/{v}/devices/{{device_id}}/acoustic":       "Base64 PCM16 window payload",
            f"{p}/{v}/devices/{{device_id}}/heartbeat":      "Liveness + battery/firmware",
            f"{p}/{v}/devices/{{device_id}}/status":         "Device-reported state",
            f"{p}/{v}/devices/{{device_id}}/diagnostics":    "Self-test results",
            f"{p}/{v}/devices/{{device_id}}/configuration":  "Backend->device config push",
            f"{p}/{v}/events/predictions":                   "Backend broadcast: prediction events",
            f"{p}/{v}/events/anomalies":                     "Backend broadcast: anomaly events",
            f"{p}/{v}/events/incidents":                     "Backend broadcast: incident events",
        },
    }
