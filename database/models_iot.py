"""
IoT extension tables for Digital Stethoscope 2.0.

New tables (all additive — do NOT modify existing models.py):
  mqtt_messages               Raw MQTT message log (capped via retention policy)
  device_heartbeats           Heartbeat history
  device_connection_events    Connect/disconnect events
  acoustic_streams            Active streaming sessions
  stream_windows              Per-window processing records
  telemetry_quality_reports   Per-window quality assessment
  processing_jobs             Background job tracking
  pipeline_condition_history  Segment condition snapshots
  correlated_events           Grouped related events
  maintenance_recommendations Rule-based inspection recommendations
  communication_benchmarks    Reproducible benchmark runs
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.engine import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MqttMessage(Base):
    __tablename__ = "mqtt_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    message_id: Mapped[Optional[str]] = mapped_column(String(36), unique=True)
    device_id: Mapped[Optional[str]] = mapped_column(String(255))
    topic: Mapped[str] = mapped_column(String(512))
    payload_type: Mapped[str] = mapped_column(String(50))  # telemetry|acoustic|heartbeat|status
    schema_version: Mapped[Optional[str]] = mapped_column(String(20))
    sequence_number: Mapped[Optional[int]] = mapped_column(Integer)
    operating_mode: Mapped[Optional[str]] = mapped_column(String(50))
    acquired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    payload_size_bytes: Mapped[Optional[int]] = mapped_column(Integer)
    validation_status: Mapped[str] = mapped_column(String(50), default="valid")  # valid|invalid|duplicate
    broker_latency_ms: Mapped[Optional[float]] = mapped_column(Float)

    __table_args__ = (
        Index("ix_mqtt_device", "device_id"),
        Index("ix_mqtt_received", "received_at"),
        Index("ix_mqtt_msg_id", "message_id"),
    )


class DeviceHeartbeat(Base):
    __tablename__ = "device_heartbeats"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(String(255))
    device_serial: Mapped[Optional[str]] = mapped_column(String(255), ForeignKey("devices.device_serial"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    firmware_version: Mapped[Optional[str]] = mapped_column(String(100))
    battery_voltage: Mapped[Optional[float]] = mapped_column(Float)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float)
    effective_sampling_rate_hz: Mapped[Optional[int]] = mapped_column(Integer)
    operating_mode: Mapped[Optional[str]] = mapped_column(String(50))

    __table_args__ = (
        Index("ix_hb_device", "device_id"),
        Index("ix_hb_ts", "timestamp"),
    )


class DeviceConnectionEvent(Base):
    __tablename__ = "device_connection_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(String(255))
    event: Mapped[str] = mapped_column(String(50))  # connected|disconnected|reconnected|lws_expired
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    reconnect_count: Mapped[int] = mapped_column(Integer, default=0)
    operating_mode: Mapped[Optional[str]] = mapped_column(String(50))
    detail: Mapped[Optional[str]] = mapped_column(Text)

    __table_args__ = (
        Index("ix_conn_device", "device_id"),
        Index("ix_conn_ts", "timestamp"),
    )


class AcousticStream(Base):
    __tablename__ = "acoustic_streams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(String(255))
    device_serial: Mapped[Optional[str]] = mapped_column(String(255))
    sampling_rate_hz: Mapped[Optional[int]] = mapped_column(Integer)
    window_duration_s: Mapped[Optional[float]] = mapped_column(Float)
    operating_mode: Mapped[str] = mapped_column(String(50))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    total_windows: Mapped[int] = mapped_column(Integer, default=0)
    failed_windows: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), default="active")

    windows = relationship("StreamWindow", back_populates="stream")

    __table_args__ = (
        Index("ix_streams_device", "device_id"),
    )


class StreamWindow(Base):
    __tablename__ = "stream_windows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    stream_id: Mapped[str] = mapped_column(String(36), ForeignKey("acoustic_streams.id"))
    recording_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("recordings.id"))
    sequence_number: Mapped[Optional[int]] = mapped_column(Integer)
    acquired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    sample_count: Mapped[Optional[int]] = mapped_column(Integer)
    quality_status: Mapped[Optional[str]] = mapped_column(String(50))
    feature_count: Mapped[Optional[int]] = mapped_column(Integer)
    predicted_label: Mapped[Optional[str]] = mapped_column(String(100))
    prediction_confidence: Mapped[Optional[float]] = mapped_column(Float)
    dsp_latency_ms: Mapped[Optional[float]] = mapped_column(Float)
    inference_latency_ms: Mapped[Optional[float]] = mapped_column(Float)
    end_to_end_ms: Mapped[Optional[float]] = mapped_column(Float)

    stream = relationship("AcousticStream", back_populates="windows")

    __table_args__ = (
        Index("ix_win_stream", "stream_id"),
        Index("ix_win_acquired", "acquired_at"),
    )


class TelemetryQualityReport(Base):
    __tablename__ = "telemetry_quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[Optional[str]] = mapped_column(String(36))
    device_id: Mapped[Optional[str]] = mapped_column(String(255))
    rms: Mapped[Optional[float]] = mapped_column(Float)
    peak: Mapped[Optional[float]] = mapped_column(Float)
    clip_fraction: Mapped[Optional[float]] = mapped_column(Float)
    nan_count: Mapped[int] = mapped_column(Integer, default=0)
    quality_status: Mapped[str] = mapped_column(String(50))
    issues: Mapped[Optional[list]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_tqr_device", "device_id"),
        Index("ix_tqr_created", "created_at"),
    )


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[Optional[str]] = mapped_column(String(36))
    device_id: Mapped[Optional[str]] = mapped_column(String(255))
    job_type: Mapped[str] = mapped_column(String(100))  # acoustic_window|batch|replay
    status: Mapped[str] = mapped_column(String(50), default="queued")
    # queued|running|completed|failed|timeout|cancelled
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[Optional[float]] = mapped_column(Float)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)

    __table_args__ = (
        Index("ix_jobs_status", "status"),
        Index("ix_jobs_device", "device_id"),
        Index("ix_jobs_queued", "queued_at"),
    )


class PipelineConditionHistory(Base):
    __tablename__ = "pipeline_condition_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pipeline_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("pipelines.id"))
    segment_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("pipeline_segments.id"))
    condition: Mapped[str] = mapped_column(String(100))
    # normal_acoustic|suspected_leakage|acoustic_anomaly|degraded_monitoring|insufficient_evidence|confirmed_incident
    evidence_summary: Mapped[Optional[dict]] = mapped_column(JSONB)
    n_predictions: Mapped[int] = mapped_column(Integer, default=0)
    leak_rate: Mapped[Optional[float]] = mapped_column(Float)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_pch_segment", "segment_id"),
        Index("ix_pch_assessed", "assessed_at"),
    )


class CorrelatedEvent(Base):
    __tablename__ = "correlated_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    group_id: Mapped[str] = mapped_column(String(36))  # correlation group
    event_type: Mapped[str] = mapped_column(String(100))
    device_id: Mapped[Optional[str]] = mapped_column(String(255))
    segment_id: Mapped[Optional[str]] = mapped_column(String(36))
    incident_id: Mapped[Optional[str]] = mapped_column(String(36))
    similarity_score: Mapped[Optional[float]] = mapped_column(Float)
    temporal_distance_s: Mapped[Optional[float]] = mapped_column(Float)
    evidence: Mapped[Optional[dict]] = mapped_column(JSONB)
    human_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_ce_group", "group_id"),
        Index("ix_ce_device", "device_id"),
        Index("ix_ce_created", "created_at"),
    )


class MaintenanceRecommendation(Base):
    __tablename__ = "maintenance_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    segment_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("pipeline_segments.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(255))
    priority: Mapped[str] = mapped_column(String(20), default="low")  # low|medium|high
    recommendation: Mapped[str] = mapped_column(Text)
    evidence_rule: Mapped[str] = mapped_column(String(255))
    # rule that triggered this recommendation
    evidence_detail: Mapped[Optional[dict]] = mapped_column(JSONB)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_mr_segment", "segment_id"),
        Index("ix_mr_created", "created_at"),
    )


class CommunicationBenchmark(Base):
    __tablename__ = "communication_benchmarks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    benchmark_name: Mapped[str] = mapped_column(String(255))
    n_devices: Mapped[int] = mapped_column(Integer)
    n_messages_expected: Mapped[int] = mapped_column(Integer)
    n_messages_received: Mapped[int] = mapped_column(Integer, default=0)
    n_duplicates: Mapped[int] = mapped_column(Integer, default=0)
    n_missing: Mapped[int] = mapped_column(Integer, default=0)
    n_out_of_order: Mapped[int] = mapped_column(Integer, default=0)
    n_validation_failures: Mapped[int] = mapped_column(Integer, default=0)
    pdr_pct: Mapped[Optional[float]] = mapped_column(Float)  # packet delivery ratio %
    throughput_msg_per_s: Mapped[Optional[float]] = mapped_column(Float)
    median_broker_latency_ms: Mapped[Optional[float]] = mapped_column(Float)
    p95_broker_latency_ms: Mapped[Optional[float]] = mapped_column(Float)
    median_processing_ms: Mapped[Optional[float]] = mapped_column(Float)
    p95_processing_ms: Mapped[Optional[float]] = mapped_column(Float)
    duration_s: Mapped[Optional[float]] = mapped_column(Float)
    operating_mode: Mapped[str] = mapped_column(String(50), default="dataset_replay")
    broker: Mapped[Optional[str]] = mapped_column(String(255))
    environment: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    notes: Mapped[Optional[str]] = mapped_column(Text)
