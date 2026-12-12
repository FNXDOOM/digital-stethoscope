"""Dataset intelligence endpoints — surface actual pipeline artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import User, Recording, Dataset
from services.core.security import get_optional_user

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])

EVIDENCE = Path("research/publication_evidence")
MANIFESTS = Path("datasets/manifests")


@router.get("")
def list_datasets(db: Session = Depends(get_db)):
    """List dataset registry entries plus local manifest info."""
    ds_rows = db.query(Dataset).all()
    result = []
    for ds in ds_rows:
        n_local = (
            db.query(func.count(Recording.id))
            .filter(Recording.dataset_id == ds.id)
            .scalar()
        )
        result.append({
            "id": ds.id,
            "dataset_key": ds.dataset_key,
            "name": ds.name,
            "doi": ds.doi,
            "license": ds.license,
            "citation": ds.citation,
            "publisher_recording_count": ds.publisher_recording_count,
            "local_recording_count": n_local or ds.local_recording_count,
            "source_url": ds.source_url,
        })
    return {"datasets": result}


@router.get("/inventory")
def dataset_inventory():
    """Return dataset_inventory.json from publication evidence."""
    p = EVIDENCE / "dataset_inventory.json"
    if not p.exists():
        raise HTTPException(404, "Dataset inventory not generated yet.")
    with open(p) as f:
        return json.load(f)


@router.get("/statistics")
def dataset_statistics():
    """Return actual label/sensor distributions from extracted features."""
    candidates = [
        Path("results/dsp/all_features_v2.csv"),
        Path("results/dsp/all_features.csv"),
        Path("results/dsp/extracted_features.csv"),
    ]
    use = next((p for p in candidates if p.exists()), None)
    if use is None:
        raise HTTPException(404, "No extracted features available.")
    import pandas as pd
    df = pd.read_csv(use)
    def _clean(d):
        return {str(k): (int(v) if isinstance(v, (int,)) else int(v) if hasattr(v, 'item') else v) for k, v in d.items()}
    stats = {
        "source": str(use),
        "total_recordings": len(df),
        "labels": df["canonical_label"].value_counts().to_dict() if "canonical_label" in df else {},
        "datasets": df["dataset_id"].value_counts().to_dict() if "dataset_id" in df else {},
        "sensor_modalities": df["sensor_modality"].value_counts().to_dict() if "sensor_modality" in df else {},
        "sampling_rates": {str(k): int(v) for k, v in df["sampling_rate_hz"].value_counts().items()} if "sampling_rate_hz" in df else {},
    }
    if "duration_s" in df:
        stats["duration_stats"] = {
            "mean": round(float(df["duration_s"].mean()), 3),
            "min": round(float(df["duration_s"].min()), 3),
            "max": round(float(df["duration_s"].max()), 3),
        }
    return stats


@router.get("/splits")
def dataset_splits():
    """Return split integrity report."""
    p = EVIDENCE / "split_integrity_report.json"
    if not p.exists():
        raise HTTPException(404, "Split integrity report not found.")
    with open(p) as f:
        return json.load(f)


@router.get("/quality-report")
def quality_report():
    """Return actual quality data: per-recording validation results from extracted features."""
    candidates = [
        Path("results/dsp/all_features_v2.csv"),
        Path("results/dsp/all_features.csv"),
        Path("results/dsp/extracted_features.csv"),
    ]
    use = next((p for p in candidates if p.exists()), None)
    if use is None:
        raise HTTPException(404, "No extracted features available.")
    import pandas as pd
    df = pd.read_csv(use)
    result = {
        "source": str(use),
        "total_recordings": int(len(df)),
        "nan_feature_rows": int(df["nan_count"].gt(0).sum()) if "nan_count" in df else 0,
        "labels": {str(k): int(v) for k, v in df["canonical_label"].value_counts().items()},
    }
    # Manifest-based audit if available
    audit_p = MANIFESTS / "audit_report.json"
    if audit_p.exists():
        try:
            with open(audit_p) as f:
                result["pipeline_audit"] = json.load(f)
        except Exception:
            pass
    # Quarantine info from publication evidence
    missing_p = EVIDENCE / "missing_evidence.md"
    if missing_p.exists():
        try:
            result["known_gaps"] = missing_p.read_text(encoding="utf-8", errors="replace")[:800]
        except Exception:
            pass
    return result


@router.get("/{dataset_key}/recordings")
def dataset_recordings(
    dataset_key: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.dataset_key == dataset_key).first()
    if ds is None:
        raise HTTPException(404, f"Dataset '{dataset_key}' not registered.")
    q = db.query(Recording).filter(Recording.dataset_id == ds.id)
    total = q.count()
    items = q.offset(offset).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id, "original_recording_id": r.original_recording_id,
                "canonical_label": r.canonical_label,
                "sampling_rate_hz": r.sampling_rate_hz,
                "duration_seconds": r.duration_seconds,
                "processing_status": r.processing_status,
            } for r in items
        ],
        "total": total, "limit": limit, "offset": offset,
    }
