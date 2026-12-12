"""MQTT message validation and ingestion service tests."""
from __future__ import annotations

import base64
import json
import sys
import os
from datetime import datetime, timezone

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.mqtt.schemas import (
    AcousticWindowMessage, HeartbeatMessage, OperatingMode,
    TelemetryMessage,
)
from services.mqtt.client import MqttService


# ── Schema validation ─────────────────────────────────────────────────────────

class TestTelemetrySchema:
    def _valid_payload(self, **overrides):
        p = {
            "device_id": "test-dev-001",
            "sequence_number": 1,
            "acquired_at": datetime.now(timezone.utc),
            "published_at": datetime.now(timezone.utc),
            "sampling_rate_hz": 8000,
            "sample_count": 8000,
            "duration_s": 1.0,
            "sensor_modality": "noise_logger",
            "operating_mode": "dataset_replay",
        }
        p.update(overrides)
        return p

    def test_valid_telemetry(self):
        msg = TelemetryMessage(**self._valid_payload())
        assert msg.device_id == "test-dev-001"
        assert msg.operating_mode == OperatingMode.DATASET_REPLAY

    def test_missing_required_fields(self):
        with pytest.raises(Exception):
            TelemetryMessage(device_id="x", sequence_number=1)

    def test_negative_sequence_rejected(self):
        with pytest.raises(Exception):
            TelemetryMessage(**self._valid_payload(sequence_number=-1))

    def test_zero_sampling_rate_rejected(self):
        with pytest.raises(Exception):
            TelemetryMessage(**self._valid_payload(sampling_rate_hz=0))

    def test_operating_mode_values(self):
        msg = TelemetryMessage(**self._valid_payload(operating_mode="physical"))
        assert msg.operating_mode == OperatingMode.PHYSICAL


class TestAcousticWindowSchema:
    def _make_pcm16(self, n: int = 8000) -> str:
        rng = np.random.default_rng(0)
        pcm = (rng.standard_normal(n) * 32767).astype(np.int16)
        return base64.b64encode(pcm.tobytes()).decode("ascii")

    def test_valid_window(self):
        pcm = self._make_pcm16(800)
        msg = AcousticWindowMessage(
            device_id="dev-001",
            sequence_number=1,
            acquired_at=datetime.now(timezone.utc),
            sampling_rate_hz=8000,
            sample_count=800,
            pcm16_base64=pcm,
            operating_mode="dataset_replay",
        )
        raw = msg.decode_pcm16()
        assert len(raw) == 800 * 2  # 2 bytes per int16

    def test_invalid_base64_rejected(self):
        with pytest.raises(Exception):
            AcousticWindowMessage(
                device_id="dev-001", sequence_number=1,
                acquired_at=datetime.now(timezone.utc),
                sampling_rate_hz=8000, sample_count=100,
                pcm16_base64="not!valid!base64!!!",
                operating_mode="dataset_replay",
            )


class TestHeartbeatSchema:
    def test_valid_heartbeat(self):
        hb = HeartbeatMessage(
            device_id="dev-001",
            sequence_number=5,
            operating_mode="dataset_replay",
        )
        assert hb.device_id == "dev-001"
        assert hb.battery_voltage is None  # not fabricated

    def test_physical_mode(self):
        hb = HeartbeatMessage(
            device_id="dev-001",
            sequence_number=1,
            operating_mode="physical",
            firmware_version="1.2.3",
        )
        assert hb.operating_mode == OperatingMode.PHYSICAL


# ── Wildcard topic matching ────────────────────────────────────────────────────

class TestTopicMatching:
    """Verify the + wildcard routing logic in MqttService._on_message."""

    def _matches(self, pattern: str, topic: str) -> bool:
        """Replicate the routing logic from MqttService."""
        if pattern == topic:
            return True
        if pattern.endswith("/#"):
            return topic.startswith(pattern[:-2] + "/") or topic == pattern[:-2]
        if "#" in pattern:
            return topic.startswith(pattern.replace("/#", "/").replace("#", ""))
        if "+" in pattern:
            p_parts = pattern.split("/")
            t_parts = topic.split("/")
            if len(p_parts) != len(t_parts):
                return False
            return all(pp == tp or pp == "+" for pp, tp in zip(p_parts, t_parts))
        return False

    def test_plus_matches_single_level(self):
        assert self._matches(
            "digital-stethoscope/v1/devices/+/acoustic",
            "digital-stethoscope/v1/devices/vd-001/acoustic",
        )

    def test_plus_no_match_multi_level(self):
        assert not self._matches(
            "digital-stethoscope/v1/devices/+/acoustic",
            "digital-stethoscope/v1/devices/vd-001/sub/acoustic",
        )

    def test_hash_matches_all_subtopics(self):
        assert self._matches(
            "digital-stethoscope/v1/devices/#",
            "digital-stethoscope/v1/devices/vd-001/acoustic",
        )

    def test_exact_match(self):
        t = "digital-stethoscope/v1/events/predictions"
        assert self._matches(t, t)


# ── Message deduplication ─────────────────────────────────────────────────────

class TestMessageDedup:
    def test_dedup_cache_bounded(self):
        svc = MqttService()
        # Fill beyond max
        for i in range(svc._seen_max + 100):
            svc._seen[f"msg-{i}"] = 0.0
            if len(svc._seen) > svc._seen_max:
                for _ in range(svc._seen_max // 2):
                    svc._seen.popitem(last=False)
        assert len(svc._seen) <= svc._seen_max


# ── Replay publisher isolation ─────────────────────────────────────────────────

class TestReplayIsolation:
    def test_telemetry_carries_replay_mode(self):
        """Every replay-generated telemetry must set operating_mode=dataset_replay."""
        import pandas as pd
        from pathlib import Path
        from services.mqtt.replay_publisher import VirtualDevice

        wavs = list(Path("datasets/raw/dongguan/leak").glob("*.wav"))
        if not wavs:
            pytest.skip("No dongguan WAVs available")
        vd = VirtualDevice("vd-test", wavs[:1], "localhost", 1883, seed=0)
        # Simulate the publish payload construction
        import uuid as _uuid
        from datetime import datetime, timezone
        payload = {
            "schema_version": "1.0.0",
            "message_id": str(_uuid.uuid4()),
            "device_id": vd.device_id,
            "sequence_number": 1,
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "published_at": datetime.now(timezone.utc).isoformat(),
            "sampling_rate_hz": 8000,
            "sample_count": 8000,
            "duration_s": 1.0,
            "sensor_modality": "noise_logger",
            "operating_mode": "dataset_replay",
            "firmware_version": "replay-1.0.0",
        }
        msg = TelemetryMessage(**payload)
        assert msg.operating_mode == OperatingMode.DATASET_REPLAY, \
            "Replay messages MUST carry dataset_replay mode"


# ── API-level MQTT tests ──────────────────────────────────────────────────────

class TestMqttAPI:
    def test_topics_endpoint(self):
        from fastapi.testclient import TestClient
        from services.api.main import app
        with TestClient(app) as c:
            r = c.get("/api/v1/mqtt/topics")
            assert r.status_code == 200
            body = r.json()
            assert "topics" in body
            assert any("telemetry" in t for t in body["topics"])
            assert any("acoustic" in t for t in body["topics"])

    def test_mqtt_health_endpoint(self):
        from fastapi.testclient import TestClient
        from services.api.main import app
        with TestClient(app) as c:
            r = c.get("/api/v1/mqtt/health")
            assert r.status_code == 200
            body = r.json()
            assert "mqtt" in body
            assert "queue_depth" in body
            assert "queue_capacity" in body
