"""
Acoustic Memory — Qdrant vector search over the 78-feature registry.
Indexes real extracted feature vectors; supports similarity search with
provenance filtering. Similarity is NOT leak probability.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

QDRANT_URL = "http://localhost:6333"
COLLECTION = "acoustic_features_v1"
VECTORS_FILE = Path("results/dsp/all_features_v2.csv")

FEATURE_COLS = None  # resolved on first use


def _get_feature_columns(df: pd.DataFrame) -> List[str]:
    global FEATURE_COLS
    if FEATURE_COLS is None:
        import sys, os
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        from ml.features.feature_registry import FEATURE_NAMES
        FEATURE_COLS = [f for f in FEATURE_NAMES if f in df.columns]
    return FEATURE_COLS


def get_client():
    from qdrant_client import QdrantClient
    return QdrantClient(url=QDRANT_URL, timeout=30)


def ensure_collection(dim: int = 78, replace: bool = False) -> dict:
    """Create the collection if missing."""
    from qdrant_client.models import Distance, VectorParams
    client = get_client()
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION in existing:
        if replace:
            client.delete_collection(COLLECTION)
        else:
            return {"status": "exists", "collection": COLLECTION}
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    return {"status": "created", "collection": COLLECTION, "dim": dim}


def index_all(limit: Optional[int] = None) -> dict:
    """Index real feature vectors from all_features.csv."""
    if not VECTORS_FILE.exists():
        return {"error": f"Feature file not found: {VECTORS_FILE}"}

    df = pd.read_csv(VECTORS_FILE)
    feats = _get_feature_columns(df)
    if len(feats) != 78:
        return {"error": f"Expected 78 features, found {len(feats)}"}

    if limit:
        df = df.head(limit)

    from qdrant_client.models import PointStruct

    # Normalize vectors (L2) for cosine similarity
    X = df[feats].fillna(0).values.astype(np.float64)
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    Xn = X / norms

    ensure_collection(dim=78, replace=True)
    client = get_client()

    BATCH = 256
    indexed = 0
    for start in range(0, len(df), BATCH):
        batch = df.iloc[start:start + BATCH]
        points = []
        for i, (_, row) in enumerate(batch.iterrows()):
            points.append(PointStruct(
                id=start + i,
                vector=Xn[start + i].tolist(),
                payload={
                    "recording_id": row.get("recording_id"),
                    "dataset": row.get("dataset_id"),
                    "canonical_label": row.get("canonical_label"),
                    "sensor_modality": row.get("sensor_modality"),
                    "sampling_rate_hz": int(row.get("sampling_rate_hz", 0)) if pd.notna(row.get("sampling_rate_hz")) else None,
                    "duration_s": float(row.get("duration_s", 0)) if pd.notna(row.get("duration_s")) else None,
                    "feature_hash": "46065bbcb298891b",
                },
            ))
        client.upsert(collection_name=COLLECTION, points=points)
        indexed += len(points)

    return {"status": "indexed", "collection": COLLECTION, "count": indexed}


def search_similar(feature_vector: List[float], top_k: int = 10,
                   dataset_filter: Optional[str] = None,
                   sensor_filter: Optional[str] = None) -> dict:
    """Cosine-similarity top-k search with optional provenance filters."""
    v = np.array(feature_vector, dtype=np.float64)
    norm = np.linalg.norm(v)
    if norm == 0:
        return {"error": "zero vector"}
    v = (v / norm).tolist()

    client = get_client()

    from qdrant_client.models import FieldCondition, Filter, MatchValue

    must = []
    if dataset_filter:
        must.append(FieldCondition(key="dataset", match=MatchValue(value=dataset_filter)))
    if sensor_filter:
        must.append(FieldCondition(key="sensor_modality", match=MatchValue(value=sensor_filter)))
    flt = Filter(must=must) if must else None

    try:
        res = client.query_points(
            collection_name=COLLECTION,
            query=v,
            limit=top_k,
            query_filter=flt,
        )
        results = res.points
    except Exception as e:
        return {"error": f"Qdrant search failed: {e}", "service_unavailable": True}

    return {
        "results": [
            {
                "score": round(float(r.score), 4),
                "recording_id": r.payload.get("recording_id"),
                "dataset": r.payload.get("dataset"),
                "canonical_label": r.payload.get("canonical_label"),
                "sensor_modality": r.payload.get("sensor_modality"),
                "sampling_rate_hz": r.payload.get("sampling_rate_hz"),
                "duration_s": r.payload.get("duration_s"),
            } for r in results
        ],
        "note": "Cosine similarity in feature space. NOT a leak probability.",
    }


def collection_info() -> dict:
    try:
        client = get_client()
        info = client.get_collection(COLLECTION)
        return {
            "status": "ok",
            "collection": COLLECTION,
            "points_count": info.points_count,
            "vector_dim": 78,
            "distance": "cosine",
        }
    except Exception as e:
        return {"status": "service_unavailable", "error": str(e)}


if __name__ == "__main__":
    import json
    print(json.dumps(index_all(), indent=2))
    print(json.dumps(collection_info(), indent=2))
