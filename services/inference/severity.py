"""
Acoustic Severity Scoring & MLModel DB Synchronization.

Computes deterministic, multi-factor severity scores (0-100) and levels
(normal, low, medium, high, critical) from ML leak probability and DSP
signal quality metrics (RMS, peak, clipping, quality status).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session


SEVERITY_ORDER = {
    "critical": 4,
    "high": 3,
    "medium": 2,
    "low": 1,
    "normal": 0,
}


def compute_reading_severity(
    predicted_label: Optional[str],
    confidence: Optional[float] = None,
    probabilities: Optional[dict] = None,
    quality_status: Optional[str] = None,
    rms: Optional[float] = None,
    peak: Optional[float] = None,
    clip_fraction: Optional[float] = None,
    snr_db: Optional[float] = None,
) -> dict:
    """Compute acoustic reading severity score (0-100) and level."""
    factors: List[str] = []

    leak_prob: Optional[float] = None
    if isinstance(probabilities, dict) and probabilities.get("leak") is not None:
        leak_prob = float(probabilities["leak"])
    elif confidence is not None and predicted_label in ("leak", "normal"):
        leak_prob = float(confidence) if predicted_label == "leak" else max(0.0, 1.0 - float(confidence))

    score = 0.0
    if leak_prob is not None:
        score += leak_prob * 75.0
        if leak_prob >= 0.85:
            factors.append(f"High ML leak probability ({leak_prob * 100:.1f}%)")
        elif leak_prob >= 0.50:
            factors.append(f"Elevated ML leak probability ({leak_prob * 100:.1f}%)")
    elif predicted_label == "leak":
        score += 60.0
        factors.append("Classified as acoustic leak")

    if rms is not None:
        if rms >= 0.25:
            score += 12.0
            factors.append(f"High acoustic RMS energy ({rms:.3f})")
        elif rms >= 0.10:
            score += 6.0
            factors.append(f"Moderate acoustic RMS energy ({rms:.3f})")

    if peak is not None and peak >= 0.85:
        score += 5.0
        factors.append(f"High peak amplitude ({peak:.3f})")

    if clip_fraction is not None and clip_fraction > 0.02:
        score += 5.0
        factors.append(f"Signal clipping detected ({clip_fraction * 100:.1f}%)")

    if quality_status in ("invalid", "degraded", "warning"):
        score += 6.0
        factors.append(f"Signal quality {quality_status}")

    if snr_db is not None and snr_db < 5.0:
        score += 4.0
        factors.append(f"Low estimated SNR ({snr_db:.1f} dB)")

    score = round(max(0.0, min(100.0, score)), 1)

    if predicted_label == "leak":
        if score >= 82.0 or (leak_prob is not None and leak_prob >= 0.90):
            level = "critical"
            action = "Immediate field verification recommended; inspect segment and isolate if leak is confirmed."
        elif score >= 65.0 or (leak_prob is not None and leak_prob >= 0.75):
            level = "high"
            action = "Schedule priority acoustic check and cross-correlate adjacent sensors."
        elif score >= 40.0 or (leak_prob is not None and leak_prob >= 0.50):
            level = "medium"
            action = "Monitor subsequent acoustic windows and inspect sensor coupling."
        else:
            level = "low"
            action = "Observe trend across upcoming readings."
    else:
        if quality_status in ("invalid", "degraded", "warning") or (clip_fraction is not None and clip_fraction > 0.05):
            level = "low"
            action = "Inspect sensor hardware / ADC gain for signal quality issues."
            if not factors:
                factors.append("Signal quality degradation detected")
        else:
            level = "normal"
            action = "No action required — acoustic signature within normal operating bounds."
            if not factors:
                factors.append("Normal acoustic signature")

    return {
        "severity_level": level,
        "severity_score": score,
        "leak_probability": round(leak_prob, 4) if leak_prob is not None else None,
        "confidence": round(float(confidence), 4) if confidence is not None else None,
        "predicted_label": predicted_label,
        "quality_status": quality_status,
        "factors": factors,
        "recommended_action": action,
    }


def ensure_models_registered(db: Session) -> Dict[str, str]:
    """
    Ensure every loaded model in ModelRegistry has a row in the PostgreSQL `models` table.
    Returns mapping {algorithm: db_model_id}.
    """
    from database.models import MLModel
    from services.inference.model_registry import get_registry

    registry = get_registry()
    mapping: Dict[str, str] = {}
    metrics_by_id = {m["id"]: m for m in registry.list_models()}

    for algo, loaded in registry._models.items():
        row = (
            db.query(MLModel)
            .filter(MLModel.name == loaded.name, MLModel.version == "1.0")
            .first()
        )
        if row is None:
            meta = metrics_by_id.get(algo, {})
            row = MLModel(
                name=loaded.name,
                algorithm=algo,
                version="1.0",
                task="binary_leak_detection",
                training_dataset_key="dongguan_hong_kong",
                feature_config_hash=loaded.feature_hash,
                feature_count=len(loaded.feature_names),
                feature_names=loaded.feature_names,
                training_metrics=meta.get("holdout_metrics") or {},
                artifact_path=str(loaded.path),
                training_seed=42,
                status="deployed" if algo == registry.get_primary_algorithm() else "approved",
                trained_at=datetime.now(timezone.utc),
            )
            db.add(row)
            db.commit()
            db.refresh(row)
        mapping[algo] = row.id
    return mapping
