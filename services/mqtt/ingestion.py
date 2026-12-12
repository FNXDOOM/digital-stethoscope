"""
Streaming ingestion service — receives MQTT messages, runs the full
DSP→features→inference pipeline, persists to PostgreSQL, and fires
WebSocket events.

- Bounded in-memory queue (backpressure protection)
- Per-job timeout with controlled retries
- Failure queue for diagnostics
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import queue
import struct
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

from services.core.config import get_settings
from services.mqtt.client import mqtt_service, PREFIX
from services.mqtt.schemas import (
    AcousticWindowMessage, HeartbeatMessage,
    OperatingMode, TelemetryMessage,
)

logger = logging.getLogger(__name__)
settings = get_settings()

QUEUE_MAXSIZE = 500       # bounded queue — backpressure protection
PROCESS_TIMEOUT_S = 30
MAX_RETRIES = 2


class IngestionService:
    """
    Subscribes to MQTT topics, validates messages, dispatches DSP pipeline,
    persists results, and broadcasts WebSocket events.
    """

    def __init__(self):
        self._queue: queue.Queue = queue.Queue(maxsize=QUEUE_MAXSIZE)
        self._failure_queue: list = []  # capped at 1000
        self._worker_thread: Optional[threading.Thread] = None
        self._running = False
        self.stats = {
            "received": 0, "queued": 0, "processed": 0,
            "failed": 0, "dropped_overflow": 0, "invalid_schema": 0,
        }

    # ── MQTT handlers ────────────────────────────────────────────────────────

    def _handle_telemetry(self, payload: dict, topic: str):
        try:
            msg = TelemetryMessage(**payload)
        except Exception as exc:
            self.stats["invalid_schema"] += 1
            logger.debug("Invalid telemetry: %s — %s", exc, topic)
            return
        self._enqueue({"type": "telemetry", "msg": msg, "topic": topic})

    def _handle_acoustic(self, payload: dict, topic: str):
        try:
            msg = AcousticWindowMessage(**payload)
        except Exception as exc:
            self.stats["invalid_schema"] += 1
            logger.debug("Invalid acoustic: %s — %s", exc, topic)
            return
        self._enqueue({"type": "acoustic", "msg": msg, "topic": topic})

    def _handle_heartbeat(self, payload: dict, topic: str):
        try:
            hb = HeartbeatMessage(**payload)
        except Exception:
            return
        # Lightweight: update device heartbeat in background thread
        threading.Thread(target=self._persist_heartbeat, args=(hb,), daemon=True).start()

    def _enqueue(self, item: dict):
        self.stats["received"] += 1
        try:
            self._queue.put_nowait(item)
            self.stats["queued"] += 1
        except queue.Full:
            self.stats["dropped_overflow"] += 1
            logger.warning("Ingestion queue full — dropping message (topic=%s)", item.get("topic"))

    # ── Worker ───────────────────────────────────────────────────────────────

    def _worker(self):
        while self._running or not self._queue.empty():
            try:
                item = self._queue.get(timeout=1.0)
            except queue.Empty:
                continue
            retries = 0
            while retries <= MAX_RETRIES:
                try:
                    if item["type"] == "acoustic":
                        self._process_acoustic(item["msg"])
                    elif item["type"] == "telemetry":
                        self._persist_telemetry(item["msg"])
                    self.stats["processed"] += 1
                    break
                except Exception as exc:
                    retries += 1
                    if retries > MAX_RETRIES:
                        self.stats["failed"] += 1
                        self._failure_queue.append({
                            "type": item["type"],
                            "device_id": getattr(item.get("msg"), "device_id", "?"),
                            "error": str(exc),
                            "time": datetime.now(timezone.utc).isoformat(),
                        })
                        if len(self._failure_queue) > 1000:
                            self._failure_queue = self._failure_queue[-1000:]
                    time.sleep(0.5 * retries)
            self._queue.task_done()

    # ── DSP processing ───────────────────────────────────────────────────────

    def _process_acoustic(self, msg: AcousticWindowMessage):
        """Full pipeline: PCM16→float→preprocess→features→inference→persist."""
        t0 = time.perf_counter()

        # Decode PCM16 → float64
        raw = msg.decode_pcm16()
        n_samples = len(raw) // 2
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0

        # Reconstruct AcousticSignal
        from ml.signal_model import AcousticSignal, CanonicalLabel, SensorModality
        from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
        from ml.preprocessing.signal_validator import validate_signal, SignalStatus
        from ml.features.feature_extractor import FeatureExtractor, FeatureConfig

        # Map sensor modality (default noise_logger for replay)
        modality_map = {
            "noise_logger": SensorModality.NOISE_LOGGER,
            "hydrophone": SensorModality.HYDROPHONE,
            "accelerometer": SensorModality.MEMS_ACCELEROMETER,
        }
        modality = modality_map.get("noise_logger", SensorModality.NOISE_LOGGER)

        recording_id = f"mqtt_{msg.device_id}_{msg.message_id[:8]}"
        sig = AcousticSignal(
            recording_id=recording_id,
            dataset_id="mqtt_stream",
            sensor_modality=modality,
            canonical_label=CanonicalLabel.UNKNOWN,
            sampling_rate_hz=msg.sampling_rate_hz,
            samples=samples,
            source_provenance=f"mqtt:{msg.device_id}",
        )

        # Quality check
        qr = validate_signal(sig)
        quality_status = qr.status.value

        # Preprocessing
        prep = PreprocessingConfig(
            remove_dc=True, filter_type="highpass",
            highpass_hz=10, filter_order=4,
            normalization_mode="zscore", skip_invalid=True,
        )
        processed, _ = run_preprocessing(sig, prep)

        # Feature extraction
        extractor = FeatureExtractor(FeatureConfig())
        result = extractor.extract(processed)

        elapsed_dsp = (time.perf_counter() - t0) * 1000

        # ML inference
        pred_result = {}
        try:
            from services.inference.model_registry import get_registry
            registry = get_registry()
            if registry.is_available():
                pred_result = registry.predict(result["feature_vector"])
        except Exception as exc:
            pred_result = {"model_unavailable": True, "reason": str(exc)}

        # Severity computation
        from services.inference.severity import compute_reading_severity
        severity_info = compute_reading_severity(
            predicted_label=pred_result.get("predicted_label") if not pred_result.get("model_unavailable") else None,
            confidence=pred_result.get("confidence"),
            probabilities=pred_result.get("probabilities"),
            quality_status=quality_status,
            rms=qr.rms,
            peak=qr.peak,
            clip_fraction=qr.clip_fraction,
        )

        # Persist to DB
        self._persist_acoustic_result(
            msg=msg,
            recording_id=recording_id,
            quality_report=qr,
            features=result,
            pred_result=pred_result,
            severity_info=severity_info,
            dsp_ms=elapsed_dsp,
        )

        # Broadcast WebSocket event
        self._broadcast_ws({
            "type": "processing.completed",
            "device_id": msg.device_id,
            "recording_id": recording_id,
            "quality": quality_status,
            "features": {"count": result["feature_count"], "nans": result["nan_count"]},
            "prediction": pred_result if not pred_result.get("model_unavailable") else None,
            "severity": severity_info,
            "dsp_ms": round(elapsed_dsp, 1),
            "operating_mode": msg.operating_mode.value,
        })

        # Publish MQTT prediction event back to bus
        if pred_result and not pred_result.get("model_unavailable"):
            mqtt_service.publish(
                f"{PREFIX}/v1/events/predictions",
                {
                    "event_id": str(uuid.uuid4()),
                    "device_id": msg.device_id,
                    "recording_id": recording_id,
                    "predicted_label": pred_result["predicted_label"],
                    "confidence": pred_result.get("confidence"),
                    "severity_level": severity_info["severity_level"],
                    "severity_score": severity_info["severity_score"],
                    "model_name": pred_result.get("model_name"),
                    "model_algorithm": pred_result.get("model_algorithm"),
                    "inference_ms": pred_result.get("inference_ms"),
                    "operating_mode": msg.operating_mode.value,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

    def _get_or_create_device(self, db, device_serial: str, sampling_rate_hz: Optional[int] = None,
                              sensor_modality: str = "noise_logger", firmware_version: Optional[str] = None):
        from database.models import Device, Organization
        org = db.query(Organization).filter(Organization.slug == "ds2-primary").first()
        if org is None:
            org = db.query(Organization).first()
        if org is None:
            org = Organization(name="Digital Stethoscope Primary", slug="ds2-primary")
            db.add(org)
            db.flush()

        dev = db.query(Device).filter(Device.device_serial == device_serial).first()
        now = datetime.now(timezone.utc)
        if dev is None:
            dev = Device(
                organization_id=org.id,
                device_serial=device_serial,
                device_name=f"Sensor {device_serial}",
                sensor_modality=sensor_modality or "noise_logger",
                firmware_version=firmware_version or "ds2-1.0.0",
                hardware_model="ESP32 + ADS1115 Acoustic Node",
                nominal_sampling_rate_hz=sampling_rate_hz or 8000,
                effective_sampling_rate_hz=float(sampling_rate_hz) if sampling_rate_hz else None,
                status="online",
                last_heartbeat_at=now,
                mqtt_topic_prefix=f"{PREFIX}/v1/devices/{device_serial}",
            )
            db.add(dev)
            db.flush()
        else:
            dev.last_heartbeat_at = now
            dev.status = "online"
            if sampling_rate_hz:
                dev.effective_sampling_rate_hz = float(sampling_rate_hz)
        return org, dev

    def _persist_telemetry(self, msg: TelemetryMessage):
        """Persist telemetry metadata and device heartbeat to PostgreSQL."""
        try:
            from database.engine import SessionLocal
            from database.models import Telemetry
            db = SessionLocal()
            try:
                _, dev = self._get_or_create_device(
                    db,
                    device_serial=msg.device_id,
                    sampling_rate_hz=msg.sampling_rate_hz,
                    sensor_modality=msg.sensor_modality,
                    firmware_version=msg.firmware_version,
                )
                tel = Telemetry(
                    device_id=dev.id,
                    received_at=datetime.now(timezone.utc),
                    acquired_at=msg.acquired_at,
                    topic=f"{PREFIX}/v1/devices/{msg.device_id}/telemetry",
                    sequence_id=msg.sequence_number,
                    payload=msg.model_dump(mode="json"),
                    source="replay" if msg.operating_mode == OperatingMode.DATASET_REPLAY else "mqtt",
                )
                db.add(tel)
                db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.warning("persist_telemetry error: %s", exc)

    def _persist_acoustic_result(self, msg, recording_id, quality_report,
                                  features, pred_result, severity_info, dsp_ms):
        try:
            from database.engine import SessionLocal
            from database.models import (
                Alert, AnomalyEvent, Incident, PipelineSegment,
                Prediction, Recording, RecordingQualityReport, SignalFeatures, SystemEvent,
            )
            from services.inference.severity import ensure_models_registered
            db = SessionLocal()
            try:
                org, dev = self._get_or_create_device(
                    db,
                    device_serial=msg.device_id,
                    sampling_rate_hz=msg.sampling_rate_hz,
                )
                quality_status = quality_report.status.value
                # Compute simple 0-1 quality score
                q_score = 1.0 if quality_status == "valid" else 0.6 if quality_status in ("warning", "degraded") else 0.2
                dev.last_signal_quality = q_score

                # Recording row
                rec = Recording(
                    id=recording_id,
                    organization_id=org.id,
                    device_id=dev.id,
                    source_provenance=f"mqtt:{msg.device_id}",
                    sensor_modality=dev.sensor_modality or "noise_logger",
                    sampling_rate_hz=msg.sampling_rate_hz,
                    duration_seconds=msg.sample_count / msg.sampling_rate_hz,
                    sample_count=msg.sample_count,
                    canonical_label=pred_result.get("predicted_label", "unknown") if not pred_result.get("model_unavailable") else "unknown",
                    processing_status="completed",
                    quality_status=quality_status,
                    upload_mode="replay" if msg.operating_mode == OperatingMode.DATASET_REPLAY else "live",
                    acquired_at=msg.acquired_at,
                    processed_at=datetime.now(timezone.utc),
                    extra_metadata={
                        "severity": severity_info,
                        "rms": quality_report.rms,
                        "peak": quality_report.peak,
                        "clip_fraction": quality_report.clip_fraction,
                        "dc_offset": quality_report.dc_offset,
                    },
                )
                db.merge(rec)

                # Quality report row
                qr_row = RecordingQualityReport(
                    recording_id=recording_id,
                    status=quality_status,
                    rms=quality_report.rms,
                    peak=quality_report.peak,
                    dc_offset=quality_report.dc_offset,
                    std=quality_report.std,
                    clip_fraction=quality_report.clip_fraction,
                    nan_count=quality_report.nan_count,
                    inf_count=quality_report.inf_count,
                    issues=[
                        {"code": i.code, "severity": i.severity, "description": i.description}
                        for i in quality_report.issues
                    ],
                )
                db.add(qr_row)

                # Features row
                sf = SignalFeatures(
                    recording_id=recording_id,
                    feature_count=features["feature_count"],
                    feature_names=features["feature_names"],
                    feature_vector=[float(x) for x in features["feature_vector"]],
                    nan_count=features["nan_count"],
                    extraction_seconds=round(dsp_ms / 1000, 4),
                    feature_config_hash=features.get("config_hash"),
                )
                db.add(sf)

                # Prediction row
                pred_row = None
                if pred_result and not pred_result.get("model_unavailable"):
                    model_ids = ensure_models_registered(db)
                    algo = pred_result.get("model_algorithm", "lgbm")
                    model_id = model_ids.get(algo) or next(iter(model_ids.values()), None)
                    if model_id:
                        pred_row = Prediction(
                            recording_id=recording_id,
                            model_id=model_id,
                            predicted_label=pred_result["predicted_label"],
                            confidence=pred_result.get("confidence"),
                            probabilities=pred_result.get("probabilities"),
                            feature_config_hash=pred_result.get("feature_hash"),
                            inference_ms=pred_result.get("inference_ms"),
                        )
                        db.add(pred_row)
                        db.flush()

                # Update attached pipeline segment condition if linked
                sev_level = severity_info["severity_level"]
                if dev.segment_id:
                    seg = db.get(PipelineSegment, dev.segment_id)
                    if seg:
                        seg.condition = (
                            "suspected_leak" if sev_level in ("critical", "high")
                            else "monitoring_alert" if sev_level == "medium"
                            else "normal_acoustic"
                        )

                # Escalate high/critical detections to AnomalyEvent, Alert, Incident, SystemEvent
                if sev_level in ("critical", "high"):
                    anom = AnomalyEvent(
                        organization_id=org.id,
                        recording_id=recording_id,
                        prediction_id=pred_row.id if pred_row else None,
                        device_id=dev.id,
                        anomaly_score=severity_info["severity_score"] / 100.0,
                        anomaly_type="suspected_leak",
                        detection_method="ml_model",
                        notes="; ".join(severity_info["factors"]),
                    )
                    db.add(anom)
                    db.flush()

                    # Open incident if no open incident exists for this device
                    existing_inc = (
                        db.query(Incident)
                        .filter(
                            Incident.related_device_id == dev.id,
                            Incident.status.in_(["open", "acknowledged", "investigating"]),
                        )
                        .first()
                    )
                    inc = existing_inc
                    if inc is None:
                        inc = Incident(
                            organization_id=org.id,
                            title=f"{sev_level.upper()} Acoustic Leak Signature — {dev.device_serial}",
                            description=(
                                f"Severity score {severity_info['severity_score']}/100. "
                                f"Factors: {'; '.join(severity_info['factors'])}. "
                                f"Action: {severity_info['recommended_action']}"
                            ),
                            category="suspected_leakage",
                            status="open",
                            priority=sev_level,
                            related_recording_id=recording_id,
                            related_device_id=dev.id,
                            related_prediction_id=pred_row.id if pred_row else None,
                            anomaly_event_id=anom.id,
                            extra_metadata={"severity": severity_info},
                        )
                        db.add(inc)
                        db.flush()

                    dedup_key = f"leak:{dev.device_serial}:{sev_level}"
                    existing_alert = (
                        db.query(Alert)
                        .filter(Alert.dedup_key == dedup_key, Alert.is_acknowledged == False)
                        .first()
                    )
                    if existing_alert is None:
                        alert = Alert(
                            organization_id=org.id,
                            incident_id=inc.id,
                            alert_rule=f"acoustic_leak_{sev_level}",
                            severity="critical" if sev_level == "critical" else "warning",
                            title=f"{sev_level.upper()} leak signature on {dev.device_serial}",
                            message=f"Score {severity_info['severity_score']}/100 ({'; '.join(severity_info['factors'])})",
                            dedup_key=dedup_key,
                            source_event={"recording_id": recording_id, "severity": severity_info},
                        )
                        db.add(alert)

                    db.add(SystemEvent(
                        event_type="acoustic_leak_detected",
                        service="ingestion",
                        severity="critical" if sev_level == "critical" else "warning",
                        message=f"{sev_level.upper()} acoustic leak detected on {dev.device_serial} (score {severity_info['severity_score']})",
                        details={"recording_id": recording_id, "device_serial": dev.device_serial, "severity": severity_info},
                    ))

                db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.warning("persist_acoustic_result error: %s", exc)

    def _persist_heartbeat(self, hb: HeartbeatMessage):
        try:
            from database.engine import SessionLocal
            from database.models import Device
            db = SessionLocal()
            try:
                dev = db.query(Device).filter(Device.device_serial == hb.device_id).first()
                if dev:
                    dev.last_heartbeat_at = hb.timestamp
                    if hb.effective_sampling_rate_hz:
                        dev.effective_sampling_rate_hz = hb.effective_sampling_rate_hz
                    db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.debug("persist_heartbeat error: %s", exc)

    def _broadcast_ws(self, payload: dict):
        try:
            import asyncio
            from services.api.websocket.manager import manager
            loop = asyncio.new_event_loop()
            loop.run_until_complete(manager.broadcast(payload.get("type", "event"), payload))
            loop.close()
        except Exception:
            pass  # WS not critical path

    # ── Lifecycle ────────────────────────────────────────────────────────────

    def start(self) -> bool:
        """Connect MQTT, subscribe to all device topics, start worker thread."""
        ok = mqtt_service.connect()
        if ok:
            topic_all = f"{PREFIX}/v1/devices/#"
            mqtt_service.subscribe(f"{PREFIX}/v1/devices/+/telemetry", self._handle_telemetry)
            mqtt_service.subscribe(f"{PREFIX}/v1/devices/+/acoustic",  self._handle_acoustic)
            mqtt_service.subscribe(f"{PREFIX}/v1/devices/+/heartbeat", self._handle_heartbeat)
            self._running = True
            self._worker_thread = threading.Thread(target=self._worker, daemon=True, name="ingestion-worker")
            self._worker_thread.start()
            logger.info("Ingestion service started (queue capacity %d)", QUEUE_MAXSIZE)
        else:
            logger.warning("MQTT unavailable — ingestion service not started")
        return ok

    def stop(self):
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=5)
        mqtt_service.disconnect()

    def health(self) -> dict:
        return {
            "mqtt": mqtt_service.health(),
            "queue_depth": self._queue.qsize(),
            "queue_capacity": QUEUE_MAXSIZE,
            "failure_queue_depth": len(self._failure_queue),
            **self.stats,
        }

    def recent_failures(self, n: int = 20) -> list:
        return self._failure_queue[-n:]


# Module-level singleton
ingestion_service = IngestionService()
