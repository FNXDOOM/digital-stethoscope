"""System health, analytics, and research artifact endpoints."""
from __future__ import annotations

import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import (
    Alert, Device, Incident, Pipeline, Prediction, Recording, SystemEvent, User,
)
from services.core.security import get_optional_user
from services.core.config import get_settings

router = APIRouter(prefix="/api/v1/system", tags=["system"])
settings = get_settings()

_started = time.time()


def _qdrant_ok() -> bool:
    try:
        from services.acoustic_memory.indexer import collection_info
        return collection_info().get("status") == "ok"
    except Exception:
        return False


def _mqtt_ok() -> bool:
    try:
        from services.mqtt.client import mqtt_service
        return mqtt_service.connected
    except Exception:
        return False


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Overall service health — checks DB connectivity and model availability."""
    from database.engine import check_connectivity
    from services.inference.model_registry import get_registry

    db_ok = check_connectivity()
    registry = get_registry()
    uptime = time.time() - _started

    services = {
        "api": "healthy",
        "postgresql": "healthy" if db_ok else "unreachable",
        "dsp_engine": "healthy",   # in-process
        "ml_inference": "available" if registry.is_available() else "model_unavailable",
        "storage": "unverified",   # verified lazily on first signed URL
        "qdrant": "healthy" if _qdrant_ok() else "unverified",
        "mqtt": "healthy" if _mqtt_ok() else "unverified",
        "websocket": "healthy",
    }
    overall = "healthy" if db_ok else "degraded"
    return {
        "status": overall,
        "services": services,
        "uptime_seconds": round(uptime, 1),
        "version": settings.app_version,
        "environment": settings.api_env,
    }


@router.get("/info")
def system_info():
    import sklearn, numpy
    try:
        import torch
        torch_v = torch.__version__
    except ImportError:
        torch_v = None
    return {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "python": platform.python_version(),
        "os": platform.system(),
        "sklearn": sklearn.__version__,
        "numpy": numpy.__version__,
        "torch": torch_v,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/metrics")
def system_metrics(db: Session = Depends(get_db)):
    """Compute operational metrics from actual database records."""
    total_recordings = db.query(func.count(Recording.id)).scalar() or 0
    processed = (
        db.query(func.count(Recording.id))
        .filter(Recording.processing_status == "completed")
        .scalar() or 0
    )
    total_predictions = db.query(func.count(Prediction.id)).scalar() or 0
    incidents_open = (
        db.query(func.count(Incident.id))
        .filter(Incident.status.in_(["open", "acknowledged", "investigating"]))
        .scalar() or 0
    )
    incidents_resolved = (
        db.query(func.count(Incident.id))
        .filter(Incident.status == "resolved")
        .scalar() or 0
    )
    label_dist = dict(
        db.query(Recording.canonical_label, func.count(Recording.id))
        .group_by(Recording.canonical_label)
        .all()
    )
    total_devices = db.query(func.count(Device.id)).scalar() or 0
    total_pipelines = db.query(func.count(Pipeline.id)).scalar() or 0
    unack_alerts = (
        db.query(func.count(Alert.id))
        .filter(Alert.is_acknowledged == False)
        .scalar() or 0
    )
    return {
        "recordings": {
            "total": total_recordings,
            "processed": processed,
            "processing_rate": round(processed / total_recordings, 4) if total_recordings else 0,
        },
        "predictions": {"total": total_predictions},
        "incidents": {
            "open": incidents_open,
            "resolved": incidents_resolved,
        },
        "devices": {"total": total_devices},
        "pipelines": {"total": total_pipelines},
        "alerts": {"unacknowledged": unack_alerts},
        "label_distribution": label_dist,
        "computed_from": "live database",
    }


@router.get("/search")
def global_search(
    q: str = Query(..., min_length=1, max_length=100),
    db: Session = Depends(get_db),
):
    """Search across devices, pipelines, incidents, and recordings."""
    term = f"%{q.strip()}%"
    devices = (
        db.query(Device)
        .filter((Device.device_serial.ilike(term)) | (Device.device_name.ilike(term)))
        .limit(5)
        .all()
    )
    pipelines = (
        db.query(Pipeline)
        .filter(Pipeline.name.ilike(term))
        .limit(5)
        .all()
    )
    incidents = (
        db.query(Incident)
        .filter(Incident.title.ilike(term))
        .order_by(Incident.created_at.desc())
        .limit(5)
        .all()
    )
    recordings = (
        db.query(Recording)
        .filter(
            (Recording.id.ilike(term)) | (Recording.source_provenance.ilike(term))
        )
        .order_by(Recording.created_at.desc())
        .limit(5)
        .all()
    )
    return {
        "query": q,
        "results": [
            *[
                {"kind": "device", "id": d.id, "title": d.device_name or d.device_serial, "subtitle": d.sensor_modality, "href": f"/devices/{d.id}"}
                for d in devices
            ],
            *[
                {"kind": "pipeline", "id": p.id, "title": p.name, "subtitle": f"{p.material or 'pipe'} · {p.status}", "href": "/pipeline-network"}
                for p in pipelines
            ],
            *[
                {"kind": "incident", "id": i.id, "title": i.title, "subtitle": f"{i.priority} · {i.status}", "href": f"/incidents/{i.id}"}
                for i in incidents
            ],
            *[
                {"kind": "reading", "id": r.id, "title": r.source_provenance or r.id, "subtitle": f"{r.canonical_label or 'unknown'} · {r.processing_status}", "href": f"/readings?highlight={r.id}"}
                for r in recordings
            ],
        ],
    }


@router.get("/events")
def recent_events(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SystemEvent)
        .order_by(SystemEvent.created_at.desc())
        .limit(limit)
        .all()
    )
    return {"items": [
        {
            "id": e.id, "event_type": e.event_type, "service": e.service,
            "severity": e.severity, "message": e.message,
            "created_at": e.created_at,
        } for e in rows
    ]}


# ── Research artifacts ────────────────────────────────────────────────────────

@router.get("/research/artifacts")
def list_research_artifacts():
    """List actual publication evidence artifacts."""
    evidence = Path("research/publication_evidence")
    if not evidence.exists():
        raise HTTPException(404, "No research evidence directory.")
    items = []
    for p in sorted(evidence.glob("**/*")):
        if p.is_file():
            items.append({
                "name": p.name,
                "path": str(p.relative_to(evidence)),
                "type": p.suffix.lstrip("."),
                "size_bytes": p.stat().st_size,
            })
    return {"items": items, "total": len(items)}


@router.get("/research/figures/{figure_name}")
def get_figure(figure_name: str):
    """Serve a publication figure file."""
    fig_dir = Path("research/publication_evidence/figures")
    for ext in ("svg", "png", "pdf"):
        p = fig_dir / f"{figure_name}.{ext}"
        if p.exists():
            from fastapi.responses import FileResponse
            return FileResponse(
                p,
                media_type={
                    "svg": "image/svg+xml",
                    "png": "image/png",
                    "pdf": "application/pdf",
                }[ext],
            )
    raise HTTPException(404, f"Figure '{figure_name}' not found.")


@router.get("/research/table/{table_name}")
def get_research_table(table_name: str):
    """Serve a generated LaTeX table."""
    p = Path("research/publication_evidence/research_tables") / f"{table_name}.tex"
    if not p.exists():
        raise HTTPException(404, f"Table '{table_name}' not found.")
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(p.read_text(encoding="utf-8"), media_type="application/x-tex")


@router.get("/research/benchmarks")
def benchmark_results():
    """Return actual DSP benchmark results."""
    p = Path("results/dsp/benchmark_results.json")
    if p.exists():
        with open(p) as f:
            return json.load(f)
    bp = Path("research/publication_evidence/benchmark_results.json")
    if bp.exists():
        with open(bp) as f:
            return json.load(f)
    raise HTTPException(404, "No benchmark results available.")
