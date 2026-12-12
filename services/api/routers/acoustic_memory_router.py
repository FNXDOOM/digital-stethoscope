"""Acoustic memory (Qdrant) endpoints."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/acoustic-memory", tags=["acoustic-memory"])


class SimilarSearchRequest(BaseModel):
    feature_vector: List[float]
    top_k: int = 10
    dataset_filter: Optional[str] = None
    sensor_filter: Optional[str] = None


@router.get("/status")
def status():
    from services.acoustic_memory.indexer import collection_info
    info = collection_info()
    if info.get("status") != "ok":
        raise HTTPException(503, f"Acoustic memory unavailable: {info.get('error')}")
    return info


@router.post("/search")
def search(req: SimilarSearchRequest):
    if len(req.feature_vector) != 78:
        raise HTTPException(422, f"Expected 78 features, got {len(req.feature_vector)}")
    from services.acoustic_memory.indexer import search_similar
    result = search_similar(
        req.feature_vector, top_k=req.top_k,
        dataset_filter=req.dataset_filter,
        sensor_filter=req.sensor_filter,
    )
    if result.get("service_unavailable") or result.get("error"):
        raise HTTPException(503, result.get("error", "Acoustic memory unavailable"))
    return result


@router.post("/reindex")
def reindex():
    """Re-index feature vectors from the extraction CSV. Auth required in production."""
    from services.acoustic_memory.indexer import index_all
    result = index_all()
    if result.get("error"):
        raise HTTPException(500, result["error"])
    return result
