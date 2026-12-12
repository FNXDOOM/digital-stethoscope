"""
ML Model Registry — loads trained artifacts from results/models/.
Verifies feature schema compatibility before allowing inference.
Never fabricates predictions when no valid model exists.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import numpy as np

logger = logging.getLogger(__name__)

MODELS_DIR = Path("results/models")
EVIDENCE_DIR = Path("research/publication_evidence")

# Expected feature order from the canonical registry
try:
    from ml.features.feature_registry import FEATURE_NAMES
    CANONICAL_FEATURES: List[str] = list(FEATURE_NAMES)
except Exception:
    CANONICAL_FEATURES = []

LABEL_MAP = {0: "normal", 1: "leak"}


def _feature_hash(feature_names: List[str]) -> str:
    s = json.dumps(feature_names, sort_keys=False)
    return hashlib.sha256(s.encode()).hexdigest()[:16]


class LoadedModel:
    """Wraps a deserialized sklearn Pipeline with metadata."""

    def __init__(self, name: str, algorithm: str, path: Path, pipeline):
        self.name = name
        self.algorithm = algorithm
        self.path = path
        self.pipeline = pipeline
        self.feature_names: List[str] = CANONICAL_FEATURES
        self.feature_hash: str = _feature_hash(CANONICAL_FEATURES)
        self.status = "loaded"

    def predict(self, feature_vector: List[float]) -> dict:
        if len(feature_vector) != len(self.feature_names):
            return {
                "error": f"Feature count mismatch: expected {len(self.feature_names)}, got {len(feature_vector)}",
                "model_unavailable": True,
            }

        X = np.array(feature_vector, dtype=np.float64).reshape(1, -1)
        t0 = time.perf_counter()

        try:
            pred_idx = int(self.pipeline.predict(X)[0])
            proba = None
            if hasattr(self.pipeline, "predict_proba"):
                proba_arr = self.pipeline.predict_proba(X)[0]
                proba = {LABEL_MAP.get(i, str(i)): round(float(p), 4) for i, p in enumerate(proba_arr)}

            inference_ms = (time.perf_counter() - t0) * 1000
            confidence = proba.get(LABEL_MAP.get(pred_idx, "unknown"), None) if proba else None

            return {
                "predicted_label": LABEL_MAP.get(pred_idx, "unknown"),
                "confidence": round(float(confidence), 4) if confidence is not None else None,
                "probabilities": proba,
                "inference_ms": round(inference_ms, 3),
                "model_name": self.name,
                "model_algorithm": self.algorithm,
                "feature_hash": self.feature_hash,
                "model_unavailable": False,
            }
        except Exception as exc:
            logger.error("Inference error in %s: %s", self.name, exc)
            return {"error": str(exc), "model_unavailable": True}


class ModelRegistry:
    """
    Loads and manages trained model artifacts.
    Maps artifact filenames to algorithm names.
    """

    _ARTIFACT_MAP = {
        "lgbm_binary.joblib": ("LightGBM", "lgbm"),
        "svm_binary.joblib":  ("SVM (RBF)", "svm"),
        "rf_binary.joblib":   ("Random Forest", "rf"),
    }

    def __init__(self):
        self._models: Dict[str, LoadedModel] = {}
        self._load_artifacts()
        self._load_comparison_metrics()

    def _load_artifacts(self):
        if not MODELS_DIR.exists():
            logger.warning("No models directory at %s", MODELS_DIR)
            return

        for filename, (name, algo) in self._ARTIFACT_MAP.items():
            path = MODELS_DIR / filename
            if not path.exists():
                logger.info("Model artifact not found: %s", path)
                continue
            try:
                pipeline = joblib.load(path)
                model = LoadedModel(name=name, algorithm=algo, path=path, pipeline=pipeline)
                self._models[algo] = model
                logger.info("Loaded model: %s from %s", name, path)
            except Exception as exc:
                logger.error("Failed to load %s: %s", path, exc)

        if not self._models:
            logger.warning("No trained models loaded. Inference unavailable.")

    def _load_comparison_metrics(self):
        """Load actual experiment results for display."""
        self._comparison_metrics: dict = {}
        csv_path = EVIDENCE_DIR / "model_comparison.csv"
        if csv_path.exists():
            try:
                import pandas as pd
                df = pd.read_csv(csv_path)
                for _, row in df.iterrows():
                    self._comparison_metrics[row["model"]] = row.to_dict()
            except Exception:
                pass

        self._cv_results: dict = {}
        cv_path = EVIDENCE_DIR / "cross_validation.csv"
        if cv_path.exists():
            try:
                import pandas as pd
                df = pd.read_csv(cv_path)
                for _, row in df.iterrows():
                    self._cv_results[row["model"]] = row.to_dict()
            except Exception:
                pass

    # ── Public API ────────────────────────────────────────────────────────────

    def list_models(self) -> List[dict]:
        result = []
        for algo, model in self._models.items():
            metrics = self._comparison_metrics.get(model.name, {})
            cv = self._cv_results.get(model.name, {})
            result.append({
                "id": algo,
                "name": model.name,
                "algorithm": algo,
                "status": "deployed" if algo == self.get_primary_algorithm() else "available",
                "artifact_path": str(model.path),
                "feature_count": len(model.feature_names),
                "feature_hash": model.feature_hash,
                "holdout_metrics": {
                    "accuracy": metrics.get("accuracy"),
                    "macro_f1": metrics.get("macro_f1"),
                    "roc_auc": metrics.get("roc_auc"),
                    "balanced_accuracy": metrics.get("balanced_accuracy"),
                },
                "cv_metrics": {
                    "f1_mean": cv.get("f1_mean"),
                    "f1_std": cv.get("f1_std"),
                    "roc_auc_mean": cv.get("roc_auc_mean"),
                } if cv else None,
            })
        return result

    def get_primary_algorithm(self) -> Optional[str]:
        """Return best available model by holdout F1."""
        if not self._models:
            return None
        best = max(
            self._models.keys(),
            key=lambda k: self._comparison_metrics.get(
                self._models[k].name, {}
            ).get("macro_f1", 0.0),
        )
        return best

    def get_primary_model(self) -> Optional[LoadedModel]:
        algo = self.get_primary_algorithm()
        return self._models.get(algo) if algo else None

    def get_model(self, algorithm: str) -> Optional[LoadedModel]:
        return self._models.get(algorithm)

    def predict(self, feature_vector: List[float], algorithm: Optional[str] = None) -> dict:
        model = self.get_model(algorithm) if algorithm else self.get_primary_model()
        if model is None:
            return {
                "model_unavailable": True,
                "reason": "No trained model loaded. Run the ML pipeline first.",
                "models_dir": str(MODELS_DIR),
            }
        result = model.predict(feature_vector)
        # Surface schema-mismatch as an explicit error (not silent unavailability)
        if result.get("model_unavailable") and result.get("error"):
            return {
                "model_unavailable": True,
                "reason": result["error"],
                "models_dir": str(MODELS_DIR),
            }
        return result

    def is_available(self) -> bool:
        return bool(self._models)

    def get_feature_importance(self) -> Optional[dict]:
        """Return actual feature importance from publication evidence."""
        path = EVIDENCE_DIR / "feature_importance.csv"
        if not path.exists():
            return None
        try:
            import pandas as pd
            df = pd.read_csv(path).head(30)
            return {
                "type": "lgbm_gain",
                "features": df["feature"].tolist(),
                "values": df["lgbm_gain"].tolist(),
                "source": "research/publication_evidence/feature_importance.csv",
            }
        except Exception:
            return None

    def get_shap_importance(self) -> Optional[dict]:
        path = EVIDENCE_DIR / "shap_importance.csv"
        if not path.exists():
            return None
        try:
            import pandas as pd
            df = pd.read_csv(path).head(20)
            return {
                "type": "shap_mean_abs",
                "features": df["feature"].tolist(),
                "values": df["shap_mean_abs"].tolist(),
                "source": "research/publication_evidence/shap_importance.csv",
                "note": "Mean absolute SHAP values from LightGBM on hold-out test set.",
            }
        except Exception:
            return None

    def get_ablation_results(self) -> Optional[list]:
        path = EVIDENCE_DIR / "ablation_results.csv"
        if not path.exists():
            return None
        try:
            import pandas as pd
            df = pd.read_csv(path)
            return df.to_dict(orient="records")
        except Exception:
            return None

    def get_cross_domain_results(self) -> Optional[list]:
        path = EVIDENCE_DIR / "cross_domain_results.csv"
        if not path.exists():
            return None
        try:
            import pandas as pd
            df = pd.read_csv(path)
            return df.to_dict(orient="records")
        except Exception:
            return None

    def get_confusion_matrices(self) -> Optional[dict]:
        path = EVIDENCE_DIR / "confusion_matrices.json"
        if not path.exists():
            return None
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            return None


# Module-level singleton
_registry: Optional[ModelRegistry] = None


def get_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        _registry = ModelRegistry()
    return _registry
