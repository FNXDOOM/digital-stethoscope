"""Live acoustic readings, severity scoring, and full signal analysis endpoints."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import (
    Alert, AnomalyEvent, Device, Incident, MLModel, Organization,
    Pipeline, PipelineSegment, Prediction, Recording, RecordingQualityReport,
    SignalFeatures, SystemEvent, User,
)
from services.core.security import get_current_user, get_optional_user
from services.inference.model_registry import get_registry
from services.inference.severity import (
    SEVERITY_ORDER, compute_reading_severity, ensure_models_registered,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["readings"])


class AnalyzeSignalRequest(BaseModel):
    device_serial: Optional[str] = None
    segment_id: Optional[str] = None
    algorithm: Optional[str] = None
    persist: bool = True
    auto_escalate: bool = True


def _serialize_reading(
    rec: Recording,
    pred: Optional[Prediction],
    model: Optional[MLModel],
    qr: Optional[RecordingQualityReport],
    dev: Optional[Device],
    seg: Optional[PipelineSegment],
    pipe: Optional[Pipeline],
) -> dict:
    extra = rec.extra_metadata if isinstance(rec.extra_metadata, dict) else {}
    cached_sev = extra.get("severity") if isinstance(extra.get("severity"), dict) else None

    rms = qr.rms if qr else extra.get("rms")
    peak = qr.peak if qr else extra.get("peak")
    dc_offset = qr.dc_offset if qr else extra.get("dc_offset")
    clip_fraction = qr.clip_fraction if qr else extra.get("clip_fraction")
    snr_db = qr.snr_db if qr else None
    quality_status = rec.quality_status or (qr.status if qr else None)

    pred_label = pred.predicted_label if pred else None
    confidence = pred.confidence if pred else None
    probs = pred.probabilities if pred else None

    severity_info = cached_sev or compute_reading_severity(
        predicted_label=pred_label,
        confidence=confidence,
        probabilities=probs,
        quality_status=quality_status,
        rms=rms,
        peak=peak,
        clip_fraction=clip_fraction,
        snr_db=snr_db,
    )

    return {
        "recording_id": rec.id,
        "source_provenance": rec.source_provenance,
        "sensor_modality": rec.sensor_modality,
        "sampling_rate_hz": rec.sampling_rate_hz,
        "duration_seconds": rec.duration_seconds,
        "channel_count": rec.channel_count,
        "sample_count": rec.sample_count,
        "canonical_label": rec.canonical_label,
        "processing_status": rec.processing_status,
        "quality_status": quality_status,
        "upload_mode": rec.upload_mode,
        "acquired_at": rec.acquired_at,
        "processed_at": rec.processed_at,
        "created_at": rec.created_at,
        # Quality metrics
        "rms": round(rms, 5) if rms is not None else None,
        "peak": round(peak, 5) if peak is not None else None,
        "dc_offset": round(dc_offset, 5) if dc_offset is not None else None,
        "clip_fraction": round(clip_fraction, 5) if clip_fraction is not None else None,
        "issues": (qr.issues or []) if qr else [],
        # Prediction
        "prediction_id": pred.id if pred else None,
        "predicted_label": pred_label,
        "confidence": confidence,
        "probabilities": probs,
        "leak_probability": severity_info.get("leak_probability"),
        "model_name": model.name if model else None,
        "model_algorithm": model.algorithm if model else None,
        "inference_ms": pred.inference_ms if pred else None,
        # Severity
        "severity_level": severity_info["severity_level"],
        "severity_score": severity_info["severity_score"],
        "severity_factors": severity_info.get("factors", []),
        "recommended_action": severity_info.get("recommended_action", ""),
        # Topology / Device context
        "device_id": dev.id if dev else rec.device_id,
        "device_serial": dev.device_serial if dev else None,
        "device_name": dev.device_name if dev else None,
        "segment_id": seg.id if seg else (dev.segment_id if dev else None),
        "segment_name": seg.name if seg else None,
        "pipeline_id": pipe.id if pipe else None,
        "pipeline_name": pipe.name if pipe else None,
    }


@router.get("/readings")
def list_readings(
    severity: Optional[str] = Query(default=None),
    predicted_label: Optional[str] = Query(default=None),
    device_id: Optional[str] = Query(default=None),
    segment_id: Optional[str] = Query(default=None),
    upload_mode: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    include_queued: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Return enriched acoustic readings with predictions, DSP quality metrics, and severity."""
    q = db.query(Recording)
    if not include_queued:
        q = q.filter(Recording.processing_status == "completed")
    if device_id:
        q = q.filter(Recording.device_id == device_id)
    if upload_mode:
        q = q.filter(Recording.upload_mode == upload_mode)

    recordings = q.order_by(Recording.created_at.desc()).limit(500).all()
    if not recordings:
        return {
            "items": [],
            "total": 0,
            "limit": limit,
            "offset": offset,
            "summary": {
                "total": 0, "critical": 0, "high": 0, "medium": 0,
                "low": 0, "normal": 0, "leaks_detected": 0, "avg_severity_score": 0.0,
            },
        }

    rec_ids = [r.id for r in recordings]

    # Batch load related records
    preds_by_rec: Dict[str, Prediction] = {}
    for p in (
        db.query(Prediction)
        .filter(Prediction.recording_id.in_(rec_ids))
        .order_by(Prediction.created_at.desc())
        .all()
    ):
        if p.recording_id not in preds_by_rec:
            preds_by_rec[p.recording_id] = p

    model_ids = {p.model_id for p in preds_by_rec.values() if p.model_id}
    models_by_id: Dict[str, MLModel] = (
        {m.id: m for m in db.query(MLModel).filter(MLModel.id.in_(model_ids)).all()}
        if model_ids else {}
    )

    qr_by_rec: Dict[str, RecordingQualityReport] = {}
    for qr in (
        db.query(RecordingQualityReport)
        .filter(RecordingQualityReport.recording_id.in_(rec_ids))
        .order_by(RecordingQualityReport.created_at.desc())
        .all()
    ):
        if qr.recording_id not in qr_by_rec:
            qr_by_rec[qr.recording_id] = qr

    dev_ids = {r.device_id for r in recordings if r.device_id}
    devs_by_id: Dict[str, Device] = (
        {d.id: d for d in db.query(Device).filter(Device.id.in_(dev_ids)).all()}
        if dev_ids else {}
    )

    seg_ids = {d.segment_id for d in devs_by_id.values() if d.segment_id}
    segs_by_id: Dict[str, PipelineSegment] = (
        {s.id: s for s in db.query(PipelineSegment).filter(PipelineSegment.id.in_(seg_ids)).all()}
        if seg_ids else {}
    )

    pipe_ids = {s.pipeline_id for s in segs_by_id.values() if s.pipeline_id}
    pipes_by_id: Dict[str, Pipeline] = (
        {p.id: p for p in db.query(Pipeline).filter(Pipeline.id.in_(pipe_ids)).all()}
        if pipe_ids else {}
    )

    all_serialized: List[dict] = []
    for rec in recordings:
        pred = preds_by_rec.get(rec.id)
        model = models_by_id.get(pred.model_id) if pred else None
        qr = qr_by_rec.get(rec.id)
        dev = devs_by_id.get(rec.device_id) if rec.device_id else None
        seg = segs_by_id.get(dev.segment_id) if (dev and dev.segment_id) else None
        pipe = pipes_by_id.get(seg.pipeline_id) if seg else None
        row = _serialize_reading(rec, pred, model, qr, dev, seg, pipe)

        if segment_id and row["segment_id"] != segment_id:
            continue
        all_serialized.append(row)

    # Summary over matching topology scope before severity/label filter
    summary = {
        "total": len(all_serialized),
        "critical": sum(1 for r in all_serialized if r["severity_level"] == "critical"),
        "high": sum(1 for r in all_serialized if r["severity_level"] == "high"),
        "medium": sum(1 for r in all_serialized if r["severity_level"] == "medium"),
        "low": sum(1 for r in all_serialized if r["severity_level"] == "low"),
        "normal": sum(1 for r in all_serialized if r["severity_level"] == "normal"),
        "leaks_detected": sum(1 for r in all_serialized if r["predicted_label"] == "leak"),
        "avg_severity_score": round(
            sum(r["severity_score"] for r in all_serialized) / len(all_serialized), 1
        ) if all_serialized else 0.0,
    }

    filtered = all_serialized
    if severity and severity != "all":
        filtered = [r for r in filtered if r["severity_level"] == severity]
    if predicted_label and predicted_label != "all":
        filtered = [r for r in filtered if r["predicted_label"] == predicted_label]
    if search:
        q_low = search.lower()
        filtered = [
            r for r in filtered
            if q_low in (r["recording_id"] or "").lower()
            or q_low in (r["device_serial"] or "").lower()
            or q_low in (r["segment_name"] or "").lower()
            or q_low in (r["source_provenance"] or "").lower()
        ]

    total = len(filtered)
    page_items = filtered[offset: offset + limit]

    return {
        "items": page_items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "summary": summary,
    }


@router.get("/readings/{recording_id}")
def get_reading_detail(recording_id: str, db: Session = Depends(get_db)):
    """Return full reading details: quality, 78 features, all model predictions, severity, incidents."""
    rec = db.get(Recording, recording_id)
    if rec is None:
        raise HTTPException(404, f"Reading '{recording_id}' not found.")

    preds = (
        db.query(Prediction)
        .filter(Prediction.recording_id == recording_id)
        .order_by(Prediction.created_at.desc())
        .all()
    )
    model_ids = {p.model_id for p in preds if p.model_id}
    models_by_id = (
        {m.id: m for m in db.query(MLModel).filter(MLModel.id.in_(model_ids)).all()}
        if model_ids else {}
    )
    primary_pred = preds[0] if preds else None
    primary_model = models_by_id.get(primary_pred.model_id) if primary_pred else None

    qr = (
        db.query(RecordingQualityReport)
        .filter(RecordingQualityReport.recording_id == recording_id)
        .order_by(RecordingQualityReport.created_at.desc())
        .first()
    )
    sf = (
        db.query(SignalFeatures)
        .filter(SignalFeatures.recording_id == recording_id)
        .order_by(SignalFeatures.created_at.desc())
        .first()
    )
    dev = db.get(Device, rec.device_id) if rec.device_id else None
    seg = db.get(PipelineSegment, dev.segment_id) if (dev and dev.segment_id) else None
    pipe = db.get(Pipeline, seg.pipeline_id) if seg else None

    base = _serialize_reading(rec, primary_pred, primary_model, qr, dev, seg, pipe)
    incidents = (
        db.query(Incident)
        .filter(Incident.related_recording_id == recording_id)
        .order_by(Incident.created_at.desc())
        .all()
    )

    return {
        **base,
        "features": {
            "feature_count": sf.feature_count if sf else 0,
            "feature_names": sf.feature_names if sf else [],
            "feature_vector": sf.feature_vector if sf else [],
            "nan_count": sf.nan_count if sf else 0,
            "extraction_seconds": sf.extraction_seconds if sf else None,
            "config_hash": sf.feature_config_hash if sf else None,
        } if sf else None,
        "predictions": [
            {
                "id": p.id,
                "predicted_label": p.predicted_label,
                "confidence": p.confidence,
                "probabilities": p.probabilities,
                "inference_ms": p.inference_ms,
                "model_name": models_by_id[p.model_id].name if p.model_id in models_by_id else None,
                "model_algorithm": models_by_id[p.model_id].algorithm if p.model_id in models_by_id else None,
                "created_at": p.created_at,
            }
            for p in preds
        ],
        "incidents": [
            {
                "id": i.id,
                "title": i.title,
                "status": i.status,
                "priority": i.priority,
                "created_at": i.created_at,
            }
            for i in incidents
        ],
    }


@router.post("/signals/{recording_id}/analyze")
async def analyze_signal_full(
    recording_id: str,
    body: Optional[AnalyzeSignalRequest] = None,
    db: Session = Depends(get_db),
):
    """
    Run the full production pipeline on an uploaded signal:
    validate -> preprocess -> 78-feature extraction -> multi-model inference ->
    severity scoring -> PostgreSQL persistence -> alert/incident escalation -> WebSocket event.
    """
    from services.api.dsp_service import _get_signal
    from ml.preprocessing.signal_validator import validate_signal
    from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
    from ml.features.feature_extractor import FeatureExtractor, FeatureConfig

    req = body or AnalyzeSignalRequest()
    signal = _get_signal(recording_id)

    qr = validate_signal(signal)
    prep = PreprocessingConfig(
        remove_dc=True, filter_type="highpass",
        highpass_hz=10, filter_order=4,
        normalization_mode="zscore", skip_invalid=True,
    )
    processed, _ = run_preprocessing(signal, prep)
    extractor = FeatureExtractor(FeatureConfig())
    feat_res = extractor.extract(processed)

    registry = get_registry()
    consensus: List[dict] = []
    primary_pred: dict = {"model_unavailable": True}

    if registry.is_available():
        for m in registry.list_models():
            res = registry.predict(feat_res["feature_vector"], algorithm=m["id"])
            if not res.get("model_unavailable"):
                consensus.append(res)
        primary_pred = registry.predict(feat_res["feature_vector"], algorithm=req.algorithm)

    severity_info = compute_reading_severity(
        predicted_label=primary_pred.get("predicted_label") if not primary_pred.get("model_unavailable") else None,
        confidence=primary_pred.get("confidence"),
        probabilities=primary_pred.get("probabilities"),
        quality_status=qr.status.value,
        rms=qr.rms,
        peak=qr.peak,
        clip_fraction=qr.clip_fraction,
    )

    persisted_incident_id = None
    if req.persist:
        org = db.query(Organization).filter(Organization.slug == "ds2-primary").first()
        if org is None:
            org = db.query(Organization).first()
        if org is None:
            org = Organization(name="Digital Stethoscope Primary", slug="ds2-primary")
            db.add(org)
            db.flush()

        dev = None
        if req.device_serial:
            dev = db.query(Device).filter(Device.device_serial == req.device_serial).first()
            if dev is None:
                dev = Device(
                    organization_id=org.id,
                    segment_id=req.segment_id,
                    device_serial=req.device_serial,
                    device_name=f"Sensor {req.device_serial}",
                    sensor_modality="noise_logger",
                    nominal_sampling_rate_hz=signal.sampling_rate_hz,
                    effective_sampling_rate_hz=float(signal.sampling_rate_hz),
                    status="online",
                    last_heartbeat_at=datetime.now(timezone.utc),
                )
                db.add(dev)
                db.flush()

        rec = db.get(Recording, recording_id)
        if rec is None:
            rec = Recording(
                id=recording_id,
                organization_id=org.id,
                device_id=dev.id if dev else None,
                source_provenance=signal.source_provenance,
                sensor_modality=signal.sensor_modality.value if hasattr(signal.sensor_modality, "value") else str(signal.sensor_modality),
                sampling_rate_hz=signal.sampling_rate_hz,
                duration_seconds=signal.duration_seconds,
                channel_count=signal.channel_count,
                sample_count=signal.sample_count,
                canonical_label=primary_pred.get("predicted_label", "unknown") if not primary_pred.get("model_unavailable") else "unknown",
                file_format="wav",
                processing_status="completed",
                quality_status=qr.status.value,
                upload_mode="upload",
                acquired_at=datetime.now(timezone.utc),
                processed_at=datetime.now(timezone.utc),
                extra_metadata={
                    "severity": severity_info,
                    "rms": qr.rms,
                    "peak": qr.peak,
                    "clip_fraction": qr.clip_fraction,
                    "dc_offset": qr.dc_offset,
                },
            )
            db.add(rec)
        else:
            rec.processing_status = "completed"
            rec.quality_status = qr.status.value
            rec.processed_at = datetime.now(timezone.utc)
            rec.extra_metadata = {
                **(rec.extra_metadata or {}),
                "severity": severity_info,
                "rms": qr.rms,
                "peak": qr.peak,
                "clip_fraction": qr.clip_fraction,
            }

        db.add(RecordingQualityReport(
            recording_id=recording_id,
            status=qr.status.value,
            rms=qr.rms,
            peak=qr.peak,
            dc_offset=qr.dc_offset,
            std=qr.std,
            clip_fraction=qr.clip_fraction,
            nan_count=qr.nan_count,
            inf_count=qr.inf_count,
            issues=[{"code": i.code, "severity": i.severity, "description": i.description} for i in qr.issues],
        ))

        db.add(SignalFeatures(
            recording_id=recording_id,
            feature_count=feat_res["feature_count"],
            feature_names=feat_res["feature_names"],
            feature_vector=[float(x) for x in feat_res["feature_vector"]],
            nan_count=feat_res["nan_count"],
            extraction_seconds=feat_res.get("processing_seconds"),
            feature_config_hash=feat_res.get("config_hash"),
        ))

        primary_pred_row = None
        if consensus:
            model_ids = ensure_models_registered(db)
            for c_pred in consensus:
                algo = c_pred.get("model_algorithm", "lgbm")
                mid = model_ids.get(algo)
                if not mid:
                    continue
                p_row = Prediction(
                    recording_id=recording_id,
                    model_id=mid,
                    predicted_label=c_pred["predicted_label"],
                    confidence=c_pred.get("confidence"),
                    probabilities=c_pred.get("probabilities"),
                    feature_config_hash=c_pred.get("feature_hash"),
                    inference_ms=c_pred.get("inference_ms"),
                )
                db.add(p_row)
                if algo == primary_pred.get("model_algorithm"):
                    primary_pred_row = p_row
            db.flush()

        sev_level = severity_info["severity_level"]
        seg_id = req.segment_id or (dev.segment_id if dev else None)
        if seg_id:
            seg = db.get(PipelineSegment, seg_id)
            if seg:
                seg.condition = (
                    "suspected_leak" if sev_level in ("critical", "high")
                    else "monitoring_alert" if sev_level == "medium"
                    else "normal_acoustic"
                )

        if req.auto_escalate and sev_level in ("critical", "high"):
            anom = AnomalyEvent(
                organization_id=org.id,
                recording_id=recording_id,
                prediction_id=primary_pred_row.id if primary_pred_row else None,
                device_id=dev.id if dev else None,
                anomaly_score=severity_info["severity_score"] / 100.0,
                anomaly_type="suspected_leak",
                detection_method="ml_model",
                notes="; ".join(severity_info["factors"]),
            )
            db.add(anom)
            db.flush()

            inc = Incident(
                organization_id=org.id,
                title=f"{sev_level.upper()} Acoustic Leak — {signal.source_provenance or recording_id}",
                description=(
                    f"Severity {severity_info['severity_score']}/100. "
                    f"Factors: {'; '.join(severity_info['factors'])}. "
                    f"Action: {severity_info['recommended_action']}"
                ),
                category="suspected_leakage",
                status="open",
                priority=sev_level,
                related_recording_id=recording_id,
                related_device_id=dev.id if dev else None,
                related_prediction_id=primary_pred_row.id if primary_pred_row else None,
                anomaly_event_id=anom.id,
                extra_metadata={"severity": severity_info},
            )
            db.add(inc)
            db.flush()
            persisted_incident_id = inc.id

            db.add(Alert(
                organization_id=org.id,
                incident_id=inc.id,
                alert_rule=f"acoustic_leak_{sev_level}",
                severity="critical" if sev_level == "critical" else "warning",
                title=f"{sev_level.upper()} acoustic leak detected ({recording_id})",
                message=f"Severity score {severity_info['severity_score']}/100",
                dedup_key=f"upload:{recording_id}",
                source_event={"recording_id": recording_id, "severity": severity_info},
            ))

            db.add(SystemEvent(
                event_type="acoustic_leak_detected",
                service="dsp_pipeline",
                severity="critical" if sev_level == "critical" else "warning",
                message=f"{sev_level.upper()} acoustic leak on uploaded recording {recording_id} (score {severity_info['severity_score']})",
                details={"recording_id": recording_id, "severity": severity_info},
            ))

        db.commit()

        # Broadcast live WebSocket update
        try:
            from services.api.websocket.manager import manager as ws_manager
            await ws_manager.broadcast("processing.completed", {
                "recording_id": recording_id,
                "device_id": req.device_serial or "upload",
                "quality": qr.status.value,
                "prediction": primary_pred if not primary_pred.get("model_unavailable") else None,
                "severity": severity_info,
                "operating_mode": "upload",
            })
        except Exception:
            pass

    return {
        "recording_id": recording_id,
        "quality": {
            "status": qr.status.value,
            "rms": qr.rms,
            "peak": qr.peak,
            "dc_offset": qr.dc_offset,
            "std": qr.std,
            "clip_fraction": qr.clip_fraction,
            "issues": [{"code": i.code, "severity": i.severity, "description": i.description} for i in qr.issues],
        },
        "features": {
            "feature_count": feat_res["feature_count"],
            "feature_names": feat_res["feature_names"],
            "feature_vector": feat_res["feature_vector"],
            "nan_count": feat_res["nan_count"],
            "config_hash": feat_res.get("config_hash"),
        },
        "primary_prediction": primary_pred,
        "model_consensus": consensus,
        "severity": severity_info,
        "persisted": req.persist,
        "incident_id": persisted_incident_id,
    }


@router.post("/readings/{recording_id}/escalate")
def escalate_reading_to_incident(
    recording_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually escalate a reading to an Incident + Alert."""
    rec = db.get(Recording, recording_id)
    if rec is None:
        raise HTTPException(404, "Recording not found.")
    org_id = rec.organization_id
    if not org_id:
        org = db.query(Organization).filter(Organization.slug == "ds2-primary").first()
        org_id = org.id if org else None
    if not org_id:
        raise HTTPException(400, "No organization configured.")

    sev = (rec.extra_metadata or {}).get("severity", {}) if isinstance(rec.extra_metadata, dict) else {}
    sev_level = sev.get("severity_level", "medium")
    priority = sev_level if sev_level in ("low", "medium", "high", "critical") else "medium"

    inc = Incident(
        organization_id=org_id,
        title=f"Operator Escalation — {rec.source_provenance or rec.id}",
        description=f"Escalated by {current_user.email}. Severity: {sev_level} ({sev.get('severity_score', 'N/A')}/100).",
        category="suspected_leakage",
        status="open",
        priority=priority,
        related_recording_id=rec.id,
        related_device_id=rec.device_id,
        extra_metadata={"severity": sev},
    )
    db.add(inc)
    db.flush()

    db.add(Alert(
        organization_id=org_id,
        incident_id=inc.id,
        alert_rule="manual_escalation",
        severity="critical" if priority == "critical" else "warning",
        title=f"Operator escalated reading {rec.id}",
        message=inc.description,
        dedup_key=f"manual:{rec.id}",
    ))
    db.commit()
    db.refresh(inc)
    return {"incident_id": inc.id, "status": inc.status, "priority": inc.priority}
