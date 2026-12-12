"""Model registry and ML inference endpoints."""
from __future__ import annotations

from typing import List, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import User
from services.core.security import get_current_user, get_optional_user
from services.inference.model_registry import get_registry

router = APIRouter(prefix="/api/v1/models", tags=["models"])


class PredictRequest(BaseModel):
    feature_vector: List[float]
    algorithm: Optional[str] = None  # lgbm|svm|rf — defaults to best


@router.get("")
def list_models(current_user: Optional[User] = Depends(get_optional_user)):
    registry = get_registry()
    return {
        "models": registry.list_models(),
        "primary_algorithm": registry.get_primary_algorithm(),
        "registry_available": registry.is_available(),
    }


@router.get("/comparison")
def model_comparison():
    """Return actual hold-out test comparison from publication evidence."""
    import pandas as pd
    from pathlib import Path
    p = Path("research/publication_evidence/model_comparison.csv")
    if not p.exists():
        raise HTTPException(404, "Model comparison results not generated yet.")
    df = pd.read_csv(p)
    # Replace NaN with None for JSON compliance
    data = df.replace({np.nan: None}).to_dict(orient="records")
    return {"data": data, "source": str(p)}


@router.get("/cross-validation")
def cross_validation_results():
    import pandas as pd
    from pathlib import Path
    p = Path("research/publication_evidence/cross_validation.csv")
    if not p.exists():
        raise HTTPException(404, "CV results not generated yet.")
    df = pd.read_csv(p)
    data = df.replace({np.nan: None}).to_dict(orient="records")
    return {"data": data, "source": str(p)}


@router.get("/confusion-matrices")
def confusion_matrices():
    registry = get_registry()
    cms = registry.get_confusion_matrices()
    if cms is None:
        raise HTTPException(404, "Confusion matrices not found.")
    label_names = ["normal", "leak"]
    return {"label_names": label_names, "matrices": cms}


@router.get("/feature-importance")
def feature_importance():
    registry = get_registry()
    fi = registry.get_feature_importance()
    if fi is None:
        raise HTTPException(404, "Feature importance not available.")
    return fi


@router.get("/shap")
def shap_importance():
    registry = get_registry()
    shap = registry.get_shap_importance()
    if shap is None:
        raise HTTPException(404, "SHAP values not available.")
    return shap


@router.get("/ablation")
def ablation_results():
    registry = get_registry()
    abl = registry.get_ablation_results()
    if abl is None:
        raise HTTPException(404, "Ablation results not available.")
    cleaned = []
    for row in abl:
        cleaned.append({k: (None if (isinstance(v, float) and v != v) else (float(v) if hasattr(v, "item") and not (v != v) else v)) for k, v in row.items()})
    return {"data": cleaned}


@router.get("/cross-domain")
def cross_domain():
    registry = get_registry()
    cd = registry.get_cross_domain_results()
    if cd is None:
        raise HTTPException(404, "Cross-domain results not available.")
    cleaned = []
    for row in cd:
        cleaned.append({k: (None if (isinstance(v, float) and v != v) else v) for k, v in row.items()})
    return {"data": cleaned}


@router.get("/hyperparameters")
def hyperparameters():
    import json
    from pathlib import Path
    p = Path("research/publication_evidence/hyperparameters.json")
    if not p.exists():
        raise HTTPException(404, "Hyperparameters not found.")
    with open(p) as f:
        return json.load(f)


@router.post("/predict")
def predict(req: PredictRequest):
    """Run inference on a pre-extracted 78-feature vector."""
    registry = get_registry()
    result = registry.predict(req.feature_vector, algorithm=req.algorithm)
    if result.get("model_unavailable"):
        raise HTTPException(503, result.get("reason", "Model unavailable."))
    return result


@router.get("/{algorithm}/info")
def model_info(algorithm: str):
    registry = get_registry()
    model = registry.get_model(algorithm)
    if model is None:
        raise HTTPException(404, f"Model '{algorithm}' not loaded.")
    metrics = next(
        (m for m in registry.list_models() if m["id"] == algorithm), None
    )
    return {
        "algorithm": algorithm,
        "name": model.name,
        "artifact_path": str(model.path),
        "feature_count": len(model.feature_names),
        "feature_hash": model.feature_hash,
        "feature_names": model.feature_names,
        "metrics": metrics,
    }
