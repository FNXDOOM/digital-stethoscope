"""Device, pipeline network, and telemetry endpoints."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import (
    Device, Incident, Organization, Pipeline, PipelineSegment,
    Prediction, Recording, RecordingQualityReport, Telemetry, User,
)
from services.core.security import get_current_user, get_optional_user
from services.inference.severity import SEVERITY_ORDER, compute_reading_severity

router = APIRouter(prefix="/api/v1", tags=["devices"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _default_org_id(db: Session, org_id: Optional[str] = None) -> str:
    if org_id:
        return org_id
    org = db.query(Organization).filter(Organization.slug == "ds2-primary").first()
    if org is None:
        org = db.query(Organization).first()
    if org is None:
        org = Organization(name="Digital Stethoscope Primary", slug="ds2-primary")
        db.add(org)
        db.flush()
    return org.id


def _derive_device_status(d: Device, now: datetime) -> str:
    if d.last_heartbeat_at:
        hb = d.last_heartbeat_at.replace(tzinfo=timezone.utc) if d.last_heartbeat_at.tzinfo is None else d.last_heartbeat_at
        age = now - hb
        if age < timedelta(minutes=5):
            return "online"
        if age < timedelta(hours=1):
            return "degraded"
        return "offline"
    return "unknown"


def _build_default_topology(pipeline_name: str, segments: List[PipelineSegment]) -> dict:
    """Build a ReactFlow topology graph (nodes & edges) from pipeline segments."""
    nodes = [
        {
            "id": "source-pump",
            "type": "junction",
            "position": {"x": 40, "y": 140},
            "data": {"label": f"{pipeline_name} Intake", "kind": "pump_station"},
        }
    ]
    edges = []
    prev_id = "source-pump"
    for idx, seg in enumerate(segments):
        node_id = f"seg-{seg.id}"
        nodes.append({
            "id": node_id,
            "type": "segment",
            "position": {"x": 280 + idx * 260, "y": 120 + (idx % 2) * 40},
            "data": {
                "segment_id": seg.id,
                "label": seg.name,
                "material": seg.material,
                "diameter_mm": seg.diameter_mm,
                "length_m": seg.length_m,
            },
        })
        edges.append({
            "id": f"e-{prev_id}-{node_id}",
            "source": prev_id,
            "target": node_id,
            "animated": True,
            "data": {"segment_id": seg.id},
        })
        prev_id = node_id

    out_id = "discharge-valve"
    nodes.append({
        "id": out_id,
        "type": "junction",
        "position": {"x": 280 + len(segments) * 260, "y": 140},
        "data": {"label": "Distribution Outflow", "kind": "valve"},
    })
    edges.append({
        "id": f"e-{prev_id}-{out_id}",
        "source": prev_id,
        "target": out_id,
        "animated": False,
    })
    return {"nodes": nodes, "edges": edges}


# ── Schemas ───────────────────────────────────────────────────────────────────

class DeviceCreate(BaseModel):
    organization_id: Optional[str] = None
    device_serial: str
    device_name: Optional[str] = None
    sensor_modality: str = "noise_logger"
    hardware_model: Optional[str] = "ESP32 + ADS1115 Acoustic Node"
    firmware_version: Optional[str] = "ds2-1.0.0"
    nominal_sampling_rate_hz: Optional[int] = 8000
    segment_id: Optional[str] = None


class DeviceUpdate(BaseModel):
    device_name: Optional[str] = None
    sensor_modality: Optional[str] = None
    hardware_model: Optional[str] = None
    firmware_version: Optional[str] = None
    nominal_sampling_rate_hz: Optional[int] = None
    segment_id: Optional[str] = None
    status: Optional[str] = None


class DeviceOut(BaseModel):
    id: str
    organization_id: str
    segment_id: Optional[str] = None
    device_serial: str
    device_name: Optional[str] = None
    sensor_modality: str
    firmware_version: Optional[str] = None
    hardware_model: Optional[str] = None
    nominal_sampling_rate_hz: Optional[int] = None
    effective_sampling_rate_hz: Optional[float] = None
    status: str
    last_heartbeat_at: Optional[datetime] = None
    last_signal_quality: Optional[float] = None

    model_config = {"from_attributes": True}


class SegmentInput(BaseModel):
    name: str
    material: Optional[str] = None
    diameter_mm: Optional[float] = None
    length_m: Optional[float] = None
    condition: Optional[str] = "normal_acoustic"


class PipelineCreate(BaseModel):
    organization_id: Optional[str] = None
    name: str
    description: Optional[str] = None
    material: Optional[str] = "ductile_iron"
    diameter_mm: Optional[float] = 300.0
    length_m: Optional[float] = 1200.0
    operating_pressure_bar: Optional[float] = 4.2
    topology: Optional[Dict[str, Any]] = None
    segments: Optional[List[SegmentInput]] = None


# ── Devices ────────────────────────────────────────────────────────────────────

@router.get("/devices")
def list_devices(
    organization_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    q = db.query(Device)
    if organization_id:
        q = q.filter(Device.organization_id == organization_id)
    devices = q.order_by(Device.created_at.desc()).all()
    now = datetime.now(timezone.utc)

    # Enrich with segment name & latest reading severity
    seg_ids = {d.segment_id for d in devices if d.segment_id}
    segs_by_id = (
        {s.id: s for s in db.query(PipelineSegment).filter(PipelineSegment.id.in_(seg_ids)).all()}
        if seg_ids else {}
    )

    out = []
    for d in devices:
        derived = _derive_device_status(d, now)
        latest_rec = (
            db.query(Recording)
            .filter(Recording.device_id == d.id, Recording.processing_status == "completed")
            .order_by(Recording.processed_at.desc())
            .first()
        )
        latest_sev = None
        latest_label = None
        if latest_rec:
            extra = latest_rec.extra_metadata if isinstance(latest_rec.extra_metadata, dict) else {}
            sev_meta = extra.get("severity") if isinstance(extra.get("severity"), dict) else None
            if sev_meta:
                latest_sev = sev_meta.get("severity_level")
                latest_label = sev_meta.get("predicted_label")
            else:
                pred = (
                    db.query(Prediction)
                    .filter(Prediction.recording_id == latest_rec.id)
                    .order_by(Prediction.created_at.desc())
                    .first()
                )
                sev_calc = compute_reading_severity(
                    predicted_label=pred.predicted_label if pred else None,
                    confidence=pred.confidence if pred else None,
                    probabilities=pred.probabilities if pred else None,
                    quality_status=latest_rec.quality_status,
                )
                latest_sev = sev_calc["severity_level"]
                latest_label = sev_calc["predicted_label"]

        seg = segs_by_id.get(d.segment_id) if d.segment_id else None
        out.append({
            **DeviceOut.model_validate(d).model_dump(),
            "derived_status": derived,
            "segment_name": seg.name if seg else None,
            "latest_severity": latest_sev,
            "latest_label": latest_label,
            "last_reading_at": latest_rec.processed_at if latest_rec else None,
        })
    return {"items": out, "total": len(out)}


@router.post("/devices", response_model=DeviceOut)
def register_device(
    body: DeviceCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    if db.query(Device).filter(Device.device_serial == body.device_serial).first():
        raise HTTPException(409, f"Device serial '{body.device_serial}' already registered.")
    org_id = _default_org_id(db, body.organization_id)
    data = body.model_dump()
    data["organization_id"] = org_id
    data["status"] = "online"
    dev = Device(**data)
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return DeviceOut.model_validate(dev)


@router.patch("/devices/{device_id}", response_model=DeviceOut)
def update_device(
    device_id: str,
    body: DeviceUpdate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    dev = db.get(Device, device_id)
    if dev is None:
        raise HTTPException(404, "Device not found.")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(dev, k, v)
    dev.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dev)
    return DeviceOut.model_validate(dev)


@router.get("/devices/{device_id}", response_model=DeviceOut)
def get_device(device_id: str, db: Session = Depends(get_db)):
    dev = db.get(Device, device_id)
    if dev is None:
        raise HTTPException(404, "Device not found.")
    return DeviceOut.model_validate(dev)


@router.get("/devices/{device_id}/telemetry")
def device_telemetry(
    device_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    if db.get(Device, device_id) is None:
        raise HTTPException(404, "Device not found.")
    rows = (
        db.query(Telemetry)
        .filter(Telemetry.device_id == device_id)
        .order_by(Telemetry.received_at.desc())
        .limit(limit)
        .all()
    )
    return {"items": [
        {
            "received_at": t.received_at, "acquired_at": t.acquired_at,
            "payload": t.payload, "signal_quality": t.signal_quality,
            "source": t.source,
        } for t in rows
    ]}


# ── Pipelines (network) ───────────────────────────────────────────────────────

@router.get("/pipelines")
def list_pipelines(
    organization_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Pipeline)
    if organization_id:
        q = q.filter(Pipeline.organization_id == organization_id)
    pipes = q.order_by(Pipeline.created_at.desc()).all()
    now = datetime.now(timezone.utc)
    out = []

    for p in pipes:
        segments = (
            db.query(PipelineSegment)
            .filter(PipelineSegment.pipeline_id == p.id)
            .order_by(PipelineSegment.segment_index.asc())
            .all()
        )
        seg_out = []
        worst_sev = "normal"
        total_open_incidents = 0

        for s in segments:
            devs = db.query(Device).filter(Device.segment_id == s.id).all()
            dev_ids = [d.id for d in devs]

            seg_sev = "normal"
            seg_score = 0.0
            last_reading_at = None
            open_inc_count = 0

            if dev_ids:
                open_inc_count = (
                    db.query(Incident)
                    .filter(
                        Incident.related_device_id.in_(dev_ids),
                        Incident.status.in_(["open", "acknowledged", "investigating"]),
                    )
                    .count()
                )
                total_open_incidents += open_inc_count

                latest_recs = (
                    db.query(Recording)
                    .filter(
                        Recording.device_id.in_(dev_ids),
                        Recording.processing_status == "completed",
                    )
                    .order_by(Recording.processed_at.desc())
                    .limit(10)
                    .all()
                )
                for r in latest_recs:
                    if last_reading_at is None:
                        last_reading_at = r.processed_at
                    extra = r.extra_metadata if isinstance(r.extra_metadata, dict) else {}
                    sev_meta = extra.get("severity") if isinstance(extra.get("severity"), dict) else None
                    if not sev_meta:
                        pred = (
                            db.query(Prediction)
                            .filter(Prediction.recording_id == r.id)
                            .order_by(Prediction.created_at.desc())
                            .first()
                        )
                        qr = (
                            db.query(RecordingQualityReport)
                            .filter(RecordingQualityReport.recording_id == r.id)
                            .order_by(RecordingQualityReport.created_at.desc())
                            .first()
                        )
                        sev_meta = compute_reading_severity(
                            predicted_label=pred.predicted_label if pred else None,
                            confidence=pred.confidence if pred else None,
                            probabilities=pred.probabilities if pred else None,
                            quality_status=r.quality_status,
                            rms=qr.rms if qr else None,
                            peak=qr.peak if qr else None,
                            clip_fraction=qr.clip_fraction if qr else None,
                        )
                    lvl = sev_meta.get("severity_level", "normal")
                    sc = float(sev_meta.get("severity_score", 0.0))
                    if SEVERITY_ORDER.get(lvl, 0) > SEVERITY_ORDER.get(seg_sev, 0):
                        seg_sev = lvl
                    if sc > seg_score:
                        seg_score = sc

            if SEVERITY_ORDER.get(seg_sev, 0) > SEVERITY_ORDER.get(worst_sev, 0):
                worst_sev = seg_sev

            derived_condition = s.condition
            if seg_sev in ("critical", "high"):
                derived_condition = "suspected_leak"
            elif seg_sev == "medium":
                derived_condition = "monitoring_alert"
            elif dev_ids and derived_condition == "unknown":
                derived_condition = "normal_acoustic"

            seg_out.append({
                "id": s.id,
                "name": s.name,
                "segment_index": s.segment_index,
                "material": s.material,
                "diameter_mm": s.diameter_mm,
                "condition": derived_condition,
                "length_m": s.length_m,
                "severity_level": seg_sev,
                "severity_score": seg_score,
                "open_incidents": open_inc_count,
                "last_reading_at": last_reading_at,
                "devices": [
                    {
                        "id": d.id,
                        "device_serial": d.device_serial,
                        "device_name": d.device_name,
                        "sensor_modality": d.sensor_modality,
                        "derived_status": _derive_device_status(d, now),
                        "last_signal_quality": d.last_signal_quality,
                    }
                    for d in devs
                ],
            })

        topo = p.topology_json or _build_default_topology(p.name, segments)
        out.append({
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "material": p.material,
            "diameter_mm": p.diameter_mm,
            "length_m": p.length_m,
            "operating_pressure_bar": p.operating_pressure_bar,
            "status": p.status,
            "overall_severity": worst_sev,
            "open_incidents": total_open_incidents,
            "topology": topo,
            "n_segments": len(seg_out),
            "segments": seg_out,
        })
    return {"items": out, "total": len(out)}


@router.post("/pipelines")
def create_pipeline(
    body: PipelineCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    org_id = _default_org_id(db, body.organization_id)
    pipe = Pipeline(
        organization_id=org_id,
        name=body.name,
        description=body.description,
        material=body.material,
        diameter_mm=body.diameter_mm,
        length_m=body.length_m,
        operating_pressure_bar=body.operating_pressure_bar,
        topology_json=body.topology,
    )
    db.add(pipe)
    db.flush()

    seg_inputs = body.segments or [
        SegmentInput(name=f"{body.name} — Segment A", material=body.material, diameter_mm=body.diameter_mm, length_m=(body.length_m or 600) / 2),
        SegmentInput(name=f"{body.name} — Segment B", material=body.material, diameter_mm=body.diameter_mm, length_m=(body.length_m or 600) / 2),
    ]
    created_segs: List[PipelineSegment] = []
    for idx, s in enumerate(seg_inputs):
        seg = PipelineSegment(
            pipeline_id=pipe.id,
            name=s.name,
            segment_index=idx,
            material=s.material or body.material,
            diameter_mm=s.diameter_mm or body.diameter_mm,
            length_m=s.length_m,
            condition=s.condition or "normal_acoustic",
        )
        db.add(seg)
        created_segs.append(seg)
    db.flush()

    if not pipe.topology_json:
        pipe.topology_json = _build_default_topology(pipe.name, created_segs)

    db.commit()
    db.refresh(pipe)
    return {"id": pipe.id, "name": pipe.name, "status": "created", "n_segments": len(created_segs)}


@router.post("/pipelines/{pipeline_id}/segments")
def add_pipeline_segment(
    pipeline_id: str,
    body: SegmentInput,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    pipe = db.get(Pipeline, pipeline_id)
    if pipe is None:
        raise HTTPException(404, "Pipeline not found.")
    existing = db.query(PipelineSegment).filter(PipelineSegment.pipeline_id == pipeline_id).all()
    next_idx = len(existing)
    seg = PipelineSegment(
        pipeline_id=pipeline_id,
        name=body.name,
        segment_index=next_idx,
        material=body.material or pipe.material,
        diameter_mm=body.diameter_mm or pipe.diameter_mm,
        length_m=body.length_m,
        condition=body.condition or "normal_acoustic",
    )
    db.add(seg)
    db.flush()
    all_segs = existing + [seg]
    pipe.topology_json = _build_default_topology(pipe.name, all_segs)
    db.commit()
    db.refresh(seg)
    return {"id": seg.id, "name": seg.name, "segment_index": seg.segment_index}


@router.patch("/segments/{segment_id}")
def update_segment(
    segment_id: str,
    body: dict,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    seg = db.get(PipelineSegment, segment_id)
    if seg is None:
        raise HTTPException(404, "Segment not found.")
    for k in ("name", "material", "diameter_mm", "length_m", "condition"):
        if k in body:
            setattr(seg, k, body[k])
    db.commit()
    db.refresh(seg)
    return {"id": seg.id, "name": seg.name, "condition": seg.condition}


@router.put("/pipelines/{pipeline_id}/topology")
def save_pipeline_topology(
    pipeline_id: str,
    body: dict,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    pipe = db.get(Pipeline, pipeline_id)
    if pipe is None:
        raise HTTPException(404, "Pipeline not found.")
    pipe.topology_json = {"nodes": body.get("nodes", []), "edges": body.get("edges", [])}
    pipe.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": pipe.id, "status": "topology_saved"}


@router.delete("/pipelines/{pipeline_id}")
def delete_pipeline(
    pipeline_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    pipe = db.get(Pipeline, pipeline_id)
    if pipe is None:
        raise HTTPException(404, "Pipeline not found.")
    # Detach devices first
    seg_ids = [s.id for s in db.query(PipelineSegment).filter(PipelineSegment.pipeline_id == pipeline_id).all()]
    if seg_ids:
        db.query(Device).filter(Device.segment_id.in_(seg_ids)).update({Device.segment_id: None}, synchronize_session=False)
    db.delete(pipe)
    db.commit()
    return {"id": pipeline_id, "status": "deleted"}


@router.post("/pipelines/bootstrap")
def bootstrap_default_network(db: Session = Depends(get_db)):
    """Create starter distribution pipeline network and assign any unassigned devices."""
    existing = db.query(Pipeline).count()
    if existing > 0:
        return {"status": "already_exists", "count": existing}

    org_id = _default_org_id(db)
    pipe = Pipeline(
        organization_id=org_id,
        name="North Zone Trunk Main",
        description="Primary pressurized potable water transmission and distribution feeder.",
        material="ductile_iron",
        diameter_mm=300.0,
        length_m=1850.0,
        operating_pressure_bar=4.5,
        status="active",
    )
    db.add(pipe)
    db.flush()

    seg_specs = [
        ("Intake & Pump Header", "ductile_iron", 350.0, 420.0, "normal_acoustic"),
        ("Sector A Trunk Line", "cast_iron", 300.0, 560.0, "normal_acoustic"),
        ("Sector B Distribution Valve", "pvc", 200.0, 480.0, "normal_acoustic"),
        ("South Terminal Lateral", "hdpe", 150.0, 390.0, "normal_acoustic"),
    ]
    segs: List[PipelineSegment] = []
    for idx, (name, mat, diam, length, cond) in enumerate(seg_specs):
        s = PipelineSegment(
            pipeline_id=pipe.id,
            name=name,
            segment_index=idx,
            material=mat,
            diameter_mm=diam,
            length_m=length,
            condition=cond,
        )
        db.add(s)
        segs.append(s)
    db.flush()

    pipe.topology_json = _build_default_topology(pipe.name, segs)

    # Assign existing devices round-robin to segments if unassigned
    unassigned = db.query(Device).filter(Device.segment_id == None).all()
    for i, dev in enumerate(unassigned):
        dev.segment_id = segs[i % len(segs)].id

    db.commit()
    return {"status": "created", "pipeline_id": pipe.id, "n_segments": len(segs)}


@router.get("/pipelines/{pipeline_id}/topology")
def pipeline_topology(pipeline_id: str, db: Session = Depends(get_db)):
    """Return the stored ReactFlow topology for the pipeline network editor."""
    pipe = db.get(Pipeline, pipeline_id)
    if pipe is None:
        raise HTTPException(404, "Pipeline not found.")
    return {"id": pipe.id, "name": pipe.name, "topology": pipe.topology_json}
