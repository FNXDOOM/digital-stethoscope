"""Tests for the Qdrant acoustic memory integration."""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))


def _qdrant_available() -> bool:
    try:
        from services.acoustic_memory.indexer import collection_info
        return collection_info().get("status") == "ok"
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _qdrant_available(),
    reason="Qdrant not running (start: docker run -d -p 6333:6333 qdrant/qdrant)",
)


class TestAcousticMemory:
    def test_collection_has_vectors(self):
        from services.acoustic_memory.indexer import collection_info
        info = collection_info()
        assert info["points_count"] >= 1000
        assert info["vector_dim"] == 78

    def test_search_returns_provenance(self):
        import pandas as pd
        from services.acoustic_memory.indexer import search_similar
        from ml.features.feature_registry import FEATURE_NAMES
        df = pd.read_csv("results/dsp/all_features.csv")
        row = df.iloc[0]
        vec = [float(x) for x in row[FEATURE_NAMES].fillna(0).values]
        result = search_similar(vec, top_k=3)
        assert "results" in result
        assert len(result["results"]) == 3
        first = result["results"][0]
        assert first["score"] > 0.9
        assert first["recording_id"] is not None
        assert first["dataset"] in ("dongguan", "hong_kong")
        assert "NOT a leak probability" in result["note"]

    def test_search_with_dataset_filter(self):
        import pandas as pd
        from services.acoustic_memory.indexer import search_similar
        from ml.features.feature_registry import FEATURE_NAMES
        df = pd.read_csv("results/dsp/all_features.csv")
        row = df[df["dataset_id"] == "dongguan"].iloc[0]
        vec = [float(x) for x in row[FEATURE_NAMES].fillna(0).values]
        result = search_similar(vec, top_k=5, dataset_filter="hong_kong")
        for r in result["results"]:
            assert r["dataset"] == "hong_kong"
