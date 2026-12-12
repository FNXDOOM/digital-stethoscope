"""Integration tests for the production backend API.

Uses FastAPI TestClient with a transactional database session against
the live Supabase PostgreSQL instance.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from fastapi.testclient import TestClient

from database.engine import SessionLocal, check_connectivity, engine, Base
import database.models  # noqa: F401


# ── Skip if DB is unreachable ──────────────────────────────────────────────────

pytestmark = pytest.mark.skipif(
    not check_connectivity(),
    reason="Supabase PostgreSQL not reachable — set DATABASE_URL in .env",
)


@pytest.fixture(scope="module")
def client():
    from services.api.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def db_session():
    session = SessionLocal()
    yield session
    session.close()


# ── Health & System ───────────────────────────────────────────────────────────

class TestSystem:
    def test_health(self, client):
        r = client.get("/api/v1/system/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "healthy"
        assert body["services"]["postgresql"] == "healthy"
        assert body["services"]["dsp_engine"] == "healthy"

    def test_info(self, client):
        r = client.get("/api/v1/system/info")
        assert r.status_code == 200
        assert "python" in r.json()

    def test_metrics(self, client):
        r = client.get("/api/v1/system/metrics")
        assert r.status_code == 200
        body = r.json()
        assert "recordings" in body
        assert "incidents" in body
        assert body["computed_from"] == "live database"


# ── Model Registry ────────────────────────────────────────────────────────────

class TestModelRegistry:
    def test_list_models(self, client):
        r = client.get("/api/v1/models")
        assert r.status_code == 200
        body = r.json()
        assert body["registry_available"] is True
        assert len(body["models"]) >= 3
        names = [m["name"] for m in body["models"]]
        assert "LightGBM" in names
        assert "SVM (RBF)" in names

    def test_model_metrics_real(self, client):
        """Verify metrics match the actual experiment CSV (not fabricated)."""
        r = client.get("/api/v1/models")
        models = {m["name"]: m for m in r.json()["models"]}
        # Read the authoritative CSV and compare
        import pandas as pd
        csv = pd.read_csv("research/publication_evidence/model_comparison.csv")
        csv_models = {row["model"]: row for _, row in csv.iterrows()}
        for name, m in models.items():
            if name in csv_models:
                expected = float(csv_models[name]["macro_f1"])
                assert m["holdout_metrics"]["macro_f1"] == pytest.approx(expected, abs=0.0005), \
                    f"{name}: API {m['holdout_metrics']['macro_f1']} != CSV {expected}"

    def test_comparison(self, client):
        r = client.get("/api/v1/models/comparison")
        assert r.status_code == 200
        data = r.json()["data"]
        assert len(data) >= 7  # 7+ models in comparison

    def test_cross_validation(self, client):
        r = client.get("/api/v1/models/cross-validation")
        assert r.status_code == 200
        assert len(r.json()["data"]) >= 6

    def test_confusion_matrices(self, client):
        r = client.get("/api/v1/models/confusion-matrices")
        assert r.status_code == 200
        assert "SVM (RBF)" in r.json()["matrices"]

    def test_feature_importance(self, client):
        r = client.get("/api/v1/models/feature-importance")
        assert r.status_code == 200
        body = r.json()
        assert body["type"] == "lgbm_gain"
        assert len(body["features"]) > 10

    def test_shap(self, client):
        r = client.get("/api/v1/models/shap")
        assert r.status_code == 200
        body = r.json()
        assert body["type"] == "shap_mean_abs"

    def test_ablation(self, client):
        r = client.get("/api/v1/models/ablation")
        assert r.status_code == 200
        families = [row["family"] for row in r.json()["data"]]
        assert "all_features" in families
        assert "time_domain" in families

    def test_cross_domain(self, client):
        r = client.get("/api/v1/models/cross-domain")
        assert r.status_code == 200
        assert len(r.json()["data"]) >= 4

    def test_hyperparameters(self, client):
        r = client.get("/api/v1/models/hyperparameters")
        assert r.status_code == 200
        assert "lgbm" in r.json()

    def test_predict_valid(self, client):
        import random
        random.seed(1)
        vec = [round(random.uniform(0.01, 0.9), 3) for _ in range(78)]
        r = client.post("/api/v1/models/predict", json={"feature_vector": vec})
        assert r.status_code == 200
        body = r.json()
        assert body["predicted_label"] in ("leak", "normal")
        assert body["model_unavailable"] is False
        assert 0 <= body["confidence"] <= 1

    def test_predict_wrong_length(self, client):
        r = client.post("/api/v1/models/predict", json={"feature_vector": [0.1, 0.2]})
        assert r.status_code == 503
        assert "mismatch" in r.json()["detail"].lower()


# ── Datasets ──────────────────────────────────────────────────────────────────

class TestDatasets:
    def test_statistics(self, client):
        r = client.get("/api/v1/datasets/statistics")
        assert r.status_code == 200
        body = r.json()
        assert body["total_recordings"] >= 100
        assert "leak" in body["labels"]
        assert "dongguan" in body["datasets"]

    def test_inventory(self, client):
        r = client.get("/api/v1/datasets/inventory")
        assert r.status_code == 200
        assert "total_recordings" in r.json()

    def test_splits(self, client):
        r = client.get("/api/v1/datasets/splits")
        assert r.status_code == 200
        assert r.json()["leakage_check"] == "PASS"

    def test_quality_report(self, client):
        r = client.get("/api/v1/datasets/quality-report")
        assert r.status_code == 200
        assert r.json()["total_recordings"] >= 100


# ── Incidents / Alerts ────────────────────────────────────────────────────────

class TestIncidents:
    _org_id = None

    def test_create_and_lifecycle(self, client, db_session):
        # Create a test org first
        from database.models import Organization
        import uuid
        org = Organization(
            id=str(uuid.uuid4()), name="Test Org",
            slug=f"test-org-{uuid.uuid4().hex[:6]}",
        )
        db_session.add(org)
        db_session.commit()
        self._org_id = org.id

        # Note: incident creation requires auth in production; here we test
        # the unauthenticated rejection
        r = client.post("/api/v1/incidents", json={
            "organization_id": self._org_id,
            "title": "Suspected leak",
            "category": "suspected_leakage",
        })
        assert r.status_code == 401  # auth required

        # Cleanup
        db_session.delete(org)
        db_session.commit()

    def test_list_incidents_empty(self, client):
        r = client.get("/api/v1/incidents")
        assert r.status_code == 200
        assert "items" in r.json()

    def test_list_alerts(self, client):
        r = client.get("/api/v1/alerts")
        assert r.status_code == 200
        assert "items" in r.json()


# ── Auth ──────────────────────────────────────────────────────────────────────

class TestAuth:
    def test_protected_endpoint_rejects_no_token(self, client):
        # /api/v1/notifications requires auth
        r = client.get("/api/v1/notifications")
        assert r.status_code == 401

    def test_protected_endpoint_rejects_bad_token(self, client):
        r = client.get(
            "/api/v1/notifications",
            headers={"Authorization": "Bearer invalid-token-xyz"},
        )
        assert r.status_code == 401


# ── DSP endpoints (legacy, preserved) ─────────────────────────────────────────

class TestDSPEndpoints:
    def test_upload_and_analyze(self, client):
        wav_dir = Path("datasets/raw/dongguan/leak")
        wavs = list(wav_dir.rglob("*.wav"))
        if not wavs:
            pytest.skip("No dongguan WAV available")
        with open(wavs[0], "rb") as f:
            r = client.post(
                "/api/v1/signals/upload",
                files={"file": (wavs[0].name, f, "audio/wav")},
            )
        assert r.status_code == 200
        rid = r.json()["recording_id"]
        assert r.json()["sampling_rate_hz"] == 8000

        for ep in ("waveform", "spectrum", "psd", "features"):
            r2 = client.get(f"/api/v1/signals/{rid}/{ep}")
            assert r2.status_code == 200, f"{ep} failed"

    def test_feature_manifest(self, client):
        r = client.get("/api/v1/features/manifest")
        assert r.status_code == 200
        body = r.json()
        assert body["feature_count"] == 78


# ── Database schema ────────────────────────────────────────────────────────────

class TestDatabase:
    def test_all_32_tables_exist(self, db_session):
        from sqlalchemy import inspect
        insp = inspect(engine)
        tables = set(insp.get_table_names())
        expected = {
            "users", "roles", "organizations", "organization_members",
            "pipelines", "pipeline_segments", "devices", "sensor_configurations",
            "calibration_records", "recordings", "recording_quality_reports",
            "telemetry", "signal_features", "datasets", "dataset_versions",
            "dataset_partitions", "models", "model_deployments", "predictions",
            "anomaly_events", "acoustic_embeddings", "experiments",
            "experiment_runs", "experiment_metrics", "incidents", "alerts",
            "notifications", "maintenance_records", "benchmark_runs",
            "research_artifacts", "audit_logs", "system_events",
        }
        # Exclude alembic_version from check
        missing = expected - tables
        assert not missing, f"Missing tables: {missing}"
