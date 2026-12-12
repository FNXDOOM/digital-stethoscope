"""Recording ingestion and management endpoints."""
from __future__ import annotations

import hashlib
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter, BackgroundTasks, Depends, File, HTTPException,
    Query, UploadFile, status,
)
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import User
from services.api.repositories.recordings import RecordingRepository
from services.core.config import get_settings
from services.core.security import get_current_user, get_optional_user
from services.core.supabase_client import upload_file, get_signed_url

router = APIRouter(prefix="/api/v1/recordings", tags=["recordings"])
settings = get_settings()

MAX_BYTES = settings.max_upload_mb * 1024 * 1024
ALLOWED_EXT = {".wav", ".flac", ".raw"}


# ── Schemas ───────────────────────────────────────────────────────────────────

class RecordingOut(BaseModel):
    id: str
    original_recording_id: Optional[str] = None
    source_provenance: Optional[str] = None
    sensor_modality: Optional[str] = None
    sampling_rate_hz: Optional[int] = None
    duration_seconds: Optional[float] = None
    channel_count: Optional[int] = None
    canonical_label: Optional[str] = None
    processing_status: str
    upload_mode: str
    file_format: Optional[str] = None
    file_size_bytes: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RecordingListResponse(BaseModel):
    items: list[RecordingOut]
    total: int
    limit: int
    offset: int


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post("", response_model=RecordingOut, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    canonical_label: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXT:
        raise HTTPException(415, f"Unsupported format '{suffix}'. Allowed: {ALLOWED_EXT}")

    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"File too large. Max {settings.max_upload_mb} MB.")

    sha256 = hashlib.sha256(data).hexdigest()
    recording_id = str(uuid.uuid4())
    storage_path = f"uploads/{recording_id}{suffix}"

    # Upload to Supabase Storage
    upload_ok = upload_file(
        bucket=settings.storage_bucket_recordings,
        path=storage_path,
        data=data,
        content_type="audio/wav" if suffix == ".wav" else "application/octet-stream",
    )

    repo = RecordingRepository(db)
    rec = repo.create(
        id=recording_id,
        organization_id=None,  # Set if multi-tenant
        uploaded_by=current_user.id,
        source_provenance=f"upload:{file.filename}",
        file_format=suffix.lstrip("."),
        file_size_bytes=len(data),
        file_checksum_sha256=sha256,
        storage_bucket=settings.storage_bucket_recordings if upload_ok else None,
        storage_path=storage_path if upload_ok else None,
        canonical_label=canonical_label,
        processing_status="queued",
        upload_mode="upload",
        acquired_at=datetime.now(timezone.utc),
    )

    # Queue DSP processing in background
    background_tasks.add_task(_process_recording, recording_id, data, suffix, db)

    return RecordingOut.model_validate(rec)


async def _process_recording(recording_id: str, data: bytes, suffix: str, db: Session):
    """Background task: load signal, extract features, run inference."""
    from services.api.repositories.recordings import RecordingRepository
    from ml.preprocessing.signal_loader import load_signal
    from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
    from ml.preprocessing.signal_validator import SignalStatus
    from ml.features.feature_extractor import FeatureExtractor, FeatureConfig
    from services.inference.model_registry import get_registry

    repo = RecordingRepository(db)

    try:
        repo.update_status(recording_id, "processing")

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)

        try:
            signal = load_signal(tmp_path, dataset_id="upload", source_provenance=f"upload:{recording_id}")
        finally:
            tmp_path.unlink(missing_ok=True)

        # Quality validation
        from ml.preprocessing.signal_validator import validate_signal
        qr = validate_signal(signal)
        repo.save_quality_report(
            recording_id,
            status=qr.status.value,
            rms=qr.rms, peak=qr.peak, dc_offset=qr.dc_offset,
            std=qr.std, clip_fraction=qr.clip_fraction,
            nan_count=qr.nan_count, inf_count=qr.inf_count,
            issues=[{"code": i.code, "severity": i.severity, "description": i.description} for i in qr.issues],
        )

        if qr.status.value == "invalid":
            repo.update_status(recording_id, "failed", quarantine_reason="Signal validation failed")
            return

        # Preprocessing
        prep = PreprocessingConfig(remove_dc=True, filter_type="highpass",
                                   highpass_hz=10, filter_order=4, normalization_mode="zscore")
        processed, _ = run_preprocessing(signal, prep)

        # Feature extraction
        extractor = FeatureExtractor(FeatureConfig())
        result = extractor.extract(processed)

        repo.save_features(
            recording_id,
            feature_count=result["feature_count"],
            feature_names=result["feature_names"],
            feature_vector=result["feature_vector"],
            nan_count=result["nan_count"],
            extraction_seconds=result.get("processing_seconds"),
            feature_config_hash=result.get("config_hash"),
        )

        # ML inference
        registry = get_registry()
        pred_data = {}
        if registry.is_available():
            pred = registry.predict(result["feature_vector"])
            if not pred.get("model_unavailable"):
                pred_data = pred
                from services.api.repositories.models_repo import ModelRepository
                from services.inference.severity import ensure_models_registered
                model_repo = ModelRepository(db)
                model_ids = ensure_models_registered(db)
                algo = pred.get("model_algorithm", "lgbm")
                model_id = model_ids.get(algo) or next(iter(model_ids.values()), None)
                if model_id:
                    model_repo.save_prediction(
                        recording_id=recording_id,
                        model_id=model_id,
                        predicted_label=pred["predicted_label"],
                        confidence=pred.get("confidence"),
                        probabilities=pred.get("probabilities"),
                        inference_ms=pred.get("inference_ms"),
                        feature_config_hash=pred.get("feature_hash"),
                    )

        from services.inference.severity import compute_reading_severity
        severity_info = compute_reading_severity(
            predicted_label=pred_data.get("predicted_label"),
            confidence=pred_data.get("confidence"),
            probabilities=pred_data.get("probabilities"),
            quality_status=qr.status.value,
            rms=qr.rms,
            peak=qr.peak,
            clip_fraction=qr.clip_fraction,
        )

        repo.update_status(
            recording_id, "completed",
            sampling_rate_hz=signal.sampling_rate_hz,
            duration_seconds=signal.duration_seconds,
            channel_count=signal.channel_count,
            sample_count=signal.sample_count,
            processed_at=datetime.now(timezone.utc),
            quality_status=qr.status.value,
            extra_metadata={
                "severity": severity_info,
                "rms": qr.rms,
                "peak": qr.peak,
                "clip_fraction": qr.clip_fraction,
            },
        )

    except Exception as exc:
        repo.update_status(recording_id, "failed", quarantine_reason=str(exc))


# ── List & Get ────────────────────────────────────────────────────────────────

@router.get("", response_model=RecordingListResponse)
def list_recordings(
    dataset_id: Optional[str] = Query(default=None),
    canonical_label: Optional[str] = Query(default=None),
    processing_status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    repo = RecordingRepository(db)
    items, total = repo.list(
        dataset_id=dataset_id,
        canonical_label=canonical_label,
        processing_status=processing_status,
        limit=limit, offset=offset,
    )
    return RecordingListResponse(
        items=[RecordingOut.model_validate(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/{recording_id}", response_model=RecordingOut)
def get_recording(
    recording_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    repo = RecordingRepository(db)
    return RecordingOut.model_validate(repo.get_or_404(recording_id))


@router.get("/{recording_id}/download-url")
def get_download_url(
    recording_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = RecordingRepository(db)
    rec = repo.get_or_404(recording_id)
    if not rec.storage_path:
        raise HTTPException(404, "No stored file for this recording.")
    url = get_signed_url(
        bucket=rec.storage_bucket or settings.storage_bucket_recordings,
        path=rec.storage_path,
        expires_in=settings.signed_url_expiry_seconds,
    )
    if not url:
        raise HTTPException(503, "Could not generate download URL.")
    return {"url": url, "expires_in_seconds": settings.signed_url_expiry_seconds}


@router.get("/{recording_id}/features")
def get_features(recording_id: str, db: Session = Depends(get_db)):
    repo = RecordingRepository(db)
    repo.get_or_404(recording_id)
    sf = repo.get_features(recording_id)
    if sf is None:
        raise HTTPException(404, "Features not yet extracted for this recording.")
    return {
        "recording_id": recording_id,
        "feature_count": sf.feature_count,
        "feature_names": sf.feature_names,
        "feature_vector": sf.feature_vector,
        "nan_count": sf.nan_count,
        "extraction_seconds": sf.extraction_seconds,
        "config_hash": sf.feature_config_hash,
    }


@router.get("/{recording_id}/quality")
def get_quality(recording_id: str, db: Session = Depends(get_db)):
    repo = RecordingRepository(db)
    repo.get_or_404(recording_id)
    qr = repo.get_quality_report(recording_id)
    if qr is None:
        raise HTTPException(404, "Quality report not yet generated.")
    return {
        "recording_id": recording_id,
        "status": qr.status,
        "rms": qr.rms, "peak": qr.peak,
        "dc_offset": qr.dc_offset, "std": qr.std,
        "clip_fraction": qr.clip_fraction,
        "nan_count": qr.nan_count, "inf_count": qr.inf_count,
        "issues": qr.issues or [],
    }
