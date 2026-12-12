"""
SQLAlchemy ORM models for Digital Stethoscope 2.0.
All timestamps are UTC. All PKs are UUIDs generated server-side.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Float, ForeignKey,
    Index, Integer, JSON, String, Text, UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.engine import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────────────────────────────────────
# Auth / Org
# ─────────────────────────────────────────────────────────────────────────────

class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    members = relationship("OrganizationMember", back_populates="organization")
    pipelines = relationship("Pipeline", back_populates="organization")
    devices = relationship("Device", back_populates="organization")
    recordings = relationship("Recording", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    supabase_user_id: Mapped[Optional[str]] = mapped_column(String(36), unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(255))
    avatar_url: Mapped[Optional[str]] = mapped_column(String(1024))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    org_memberships = relationship("OrganizationMember", back_populates="user")

    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_supabase_id", "supabase_user_id"),
    )


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    # admin | operator | researcher | viewer
    description: Mapped[Optional[str]] = mapped_column(Text)
    permissions: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class OrganizationMember(Base):
    __tablename__ = "organization_members"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"))
    role_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("roles.id"))
    role_name: Mapped[str] = mapped_column(String(50), default="viewer")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    organization = relationship("Organization", back_populates="members")
    user = relationship("User", back_populates="org_memberships")

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Infrastructure
# ─────────────────────────────────────────────────────────────────────────────

class Pipeline(Base):
    __tablename__ = "pipelines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    material: Mapped[Optional[str]] = mapped_column(String(100))   # steel|cast_iron|pvc|hdpe|...
    diameter_mm: Mapped[Optional[float]] = mapped_column(Float)
    wall_thickness_mm: Mapped[Optional[float]] = mapped_column(Float)
    length_m: Mapped[Optional[float]] = mapped_column(Float)
    operating_pressure_bar: Mapped[Optional[float]] = mapped_column(Float)
    installation_year: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(50), default="active")
    topology_json: Mapped[Optional[dict]] = mapped_column(JSONB)   # ReactFlow nodes/edges
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    organization = relationship("Organization", back_populates="pipelines")
    segments = relationship("PipelineSegment", back_populates="pipeline")

    __table_args__ = (
        Index("ix_pipelines_org", "organization_id"),
    )


class PipelineSegment(Base):
    __tablename__ = "pipeline_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pipeline_id: Mapped[str] = mapped_column(String(36), ForeignKey("pipelines.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    segment_index: Mapped[int] = mapped_column(Integer, default=0)
    start_node_id: Mapped[Optional[str]] = mapped_column(String(100))
    end_node_id: Mapped[Optional[str]] = mapped_column(String(100))
    length_m: Mapped[Optional[float]] = mapped_column(Float)
    material: Mapped[Optional[str]] = mapped_column(String(100))
    diameter_mm: Mapped[Optional[float]] = mapped_column(Float)
    condition: Mapped[str] = mapped_column(String(50), default="unknown")
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    pipeline = relationship("Pipeline", back_populates="segments")
    devices = relationship("Device", back_populates="segment")


# ─────────────────────────────────────────────────────────────────────────────
# Devices
# ─────────────────────────────────────────────────────────────────────────────

class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    segment_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("pipeline_segments.id"))
    device_serial: Mapped[str] = mapped_column(String(255), unique=True)
    device_name: Mapped[Optional[str]] = mapped_column(String(255))
    sensor_modality: Mapped[str] = mapped_column(String(100))  # noise_logger|hydrophone|accelerometer|...
    firmware_version: Mapped[Optional[str]] = mapped_column(String(100))
    hardware_model: Mapped[Optional[str]] = mapped_column(String(255))
    adc_config: Mapped[Optional[dict]] = mapped_column(JSONB)
    nominal_sampling_rate_hz: Mapped[Optional[int]] = mapped_column(Integer)
    effective_sampling_rate_hz: Mapped[Optional[float]] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(50), default="unknown")  # online|offline|degraded|unknown
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_signal_quality: Mapped[Optional[float]] = mapped_column(Float)
    mqtt_topic_prefix: Mapped[Optional[str]] = mapped_column(String(255))
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    organization = relationship("Organization", back_populates="devices")
    segment = relationship("PipelineSegment", back_populates="devices")
    calibrations = relationship("CalibrationRecord", back_populates="device")
    sensor_configs = relationship("SensorConfiguration", back_populates="device")
    recordings = relationship("Recording", back_populates="device")

    __table_args__ = (
        Index("ix_devices_org", "organization_id"),
        Index("ix_devices_serial", "device_serial"),
    )


class SensorConfiguration(Base):
    __tablename__ = "sensor_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id", ondelete="CASCADE"))
    config_version: Mapped[str] = mapped_column(String(50))
    config_hash: Mapped[Optional[str]] = mapped_column(String(64))
    sampling_rate_hz: Mapped[Optional[int]] = mapped_column(Integer)
    gain: Mapped[Optional[float]] = mapped_column(Float)
    filter_config: Mapped[Optional[dict]] = mapped_column(JSONB)
    adc_resolution_bits: Mapped[Optional[int]] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    device = relationship("Device", back_populates="sensor_configs")


class CalibrationRecord(Base):
    __tablename__ = "calibration_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id", ondelete="CASCADE"))
    calibration_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    performed_by: Mapped[Optional[str]] = mapped_column(String(255))
    calibration_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    next_calibration_due: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    device = relationship("Device", back_populates="calibrations")


# ─────────────────────────────────────────────────────────────────────────────
# Datasets
# ─────────────────────────────────────────────────────────────────────────────

class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dataset_key: Mapped[str] = mapped_column(String(100), unique=True)  # dongguan|hong_kong|...
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text)
    doi: Mapped[Optional[str]] = mapped_column(String(255))
    license: Mapped[Optional[str]] = mapped_column(String(255))
    publisher_recording_count: Mapped[Optional[int]] = mapped_column(Integer)
    local_recording_count: Mapped[Optional[int]] = mapped_column(Integer)
    source_url: Mapped[Optional[str]] = mapped_column(String(1024))
    citation: Mapped[Optional[str]] = mapped_column(Text)
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    versions = relationship("DatasetVersion", back_populates="dataset")
    recordings = relationship("Recording", back_populates="dataset")


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"))
    version: Mapped[str] = mapped_column(String(50))
    manifest_hash: Mapped[Optional[str]] = mapped_column(String(64))
    recording_count: Mapped[Optional[int]] = mapped_column(Integer)
    split_strategy: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    dataset = relationship("Dataset", back_populates="versions")


class DatasetPartition(Base):
    __tablename__ = "dataset_partitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dataset_version_id: Mapped[str] = mapped_column(String(36), ForeignKey("dataset_versions.id"))
    partition_name: Mapped[str] = mapped_column(String(50))  # train|val|test
    recording_ids: Mapped[Optional[list]] = mapped_column(JSONB)
    n_recordings: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# ─────────────────────────────────────────────────────────────────────────────
# Recordings
# ─────────────────────────────────────────────────────────────────────────────

class Recording(Base):
    __tablename__ = "recordings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("organizations.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    dataset_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("datasets.id"))
    original_recording_id: Mapped[Optional[str]] = mapped_column(String(255))
    source_provenance: Mapped[Optional[str]] = mapped_column(String(512))
    group_id: Mapped[Optional[str]] = mapped_column(String(255))

    # Signal metadata
    sensor_modality: Mapped[Optional[str]] = mapped_column(String(100))
    sampling_rate_hz: Mapped[Optional[int]] = mapped_column(Integer)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float)
    channel_count: Mapped[Optional[int]] = mapped_column(Integer, default=1)
    sample_count: Mapped[Optional[int]] = mapped_column(Integer)
    measurement_unit: Mapped[Optional[str]] = mapped_column(String(50))

    # Labels
    canonical_label: Mapped[Optional[str]] = mapped_column(String(100))
    # leak|normal|environmental_noise|unknown
    original_label: Mapped[Optional[str]] = mapped_column(String(255))

    # Storage
    storage_bucket: Mapped[Optional[str]] = mapped_column(String(255))
    storage_path: Mapped[Optional[str]] = mapped_column(String(1024))
    file_format: Mapped[Optional[str]] = mapped_column(String(20))  # wav|flac|raw
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer)
    file_checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64))

    # Processing
    processing_status: Mapped[str] = mapped_column(String(50), default="pending")
    # pending|queued|processing|completed|failed|cancelled
    processing_config_hash: Mapped[Optional[str]] = mapped_column(String(64))
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    quality_status: Mapped[Optional[str]] = mapped_column(String(50))
    quarantine_reason: Mapped[Optional[str]] = mapped_column(Text)

    # Acquisition
    acquired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[Optional[str]] = mapped_column(String(36))
    upload_mode: Mapped[str] = mapped_column(String(50), default="dataset")
    # dataset|upload|live|replay

    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    organization = relationship("Organization", back_populates="recordings")
    device = relationship("Device", back_populates="recordings")
    dataset = relationship("Dataset", back_populates="recordings")
    quality_reports = relationship("RecordingQualityReport", back_populates="recording")
    signal_features = relationship("SignalFeatures", back_populates="recording")
    predictions = relationship("Prediction", back_populates="recording")

    __table_args__ = (
        Index("ix_recordings_org", "organization_id"),
        Index("ix_recordings_dataset", "dataset_id"),
        Index("ix_recordings_status", "processing_status"),
        Index("ix_recordings_label", "canonical_label"),
        Index("ix_recordings_acquired", "acquired_at"),
    )


class RecordingQualityReport(Base):
    __tablename__ = "recording_quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(50))  # valid|invalid|warning
    rms: Mapped[Optional[float]] = mapped_column(Float)
    peak: Mapped[Optional[float]] = mapped_column(Float)
    dc_offset: Mapped[Optional[float]] = mapped_column(Float)
    std: Mapped[Optional[float]] = mapped_column(Float)
    clip_fraction: Mapped[Optional[float]] = mapped_column(Float)
    nan_count: Mapped[int] = mapped_column(Integer, default=0)
    inf_count: Mapped[int] = mapped_column(Integer, default=0)
    snr_db: Mapped[Optional[float]] = mapped_column(Float)
    issues: Mapped[Optional[list]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    recording = relationship("Recording", back_populates="quality_reports")


class Telemetry(Base):
    __tablename__ = "telemetry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id", ondelete="CASCADE"))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    acquired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    topic: Mapped[Optional[str]] = mapped_column(String(512))
    sequence_id: Mapped[Optional[int]] = mapped_column(Integer)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB)
    signal_quality: Mapped[Optional[float]] = mapped_column(Float)
    battery_voltage: Mapped[Optional[float]] = mapped_column(Float)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(50), default="mqtt")  # mqtt|api|replay

    __table_args__ = (
        Index("ix_telemetry_device", "device_id"),
        Index("ix_telemetry_received", "received_at"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Features & Embeddings
# ─────────────────────────────────────────────────────────────────────────────

class SignalFeatures(Base):
    __tablename__ = "signal_features"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"))
    feature_config_hash: Mapped[Optional[str]] = mapped_column(String(64))
    feature_count: Mapped[int] = mapped_column(Integer)
    feature_names: Mapped[Optional[list]] = mapped_column(JSONB)
    feature_vector: Mapped[Optional[list]] = mapped_column(JSONB)
    nan_count: Mapped[int] = mapped_column(Integer, default=0)
    extraction_seconds: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    recording = relationship("Recording", back_populates="signal_features")

    __table_args__ = (
        Index("ix_features_recording", "recording_id"),
    )


class AcousticEmbedding(Base):
    __tablename__ = "acoustic_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id"))
    qdrant_id: Mapped[Optional[str]] = mapped_column(String(36))
    collection_name: Mapped[str] = mapped_column(String(255))
    embedding_dim: Mapped[int] = mapped_column(Integer)
    embedding_version: Mapped[str] = mapped_column(String(50), default="features_v1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_embeddings_recording", "recording_id"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Models & MLOps
# ─────────────────────────────────────────────────────────────────────────────

class MLModel(Base):
    __tablename__ = "models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255))
    algorithm: Mapped[str] = mapped_column(String(100))
    # lgbm|svm|rf|xgb|cnn1d|lr|...
    version: Mapped[str] = mapped_column(String(50))
    task: Mapped[str] = mapped_column(String(100), default="binary_leak_detection")
    training_dataset_key: Mapped[Optional[str]] = mapped_column(String(100))
    dataset_split_hash: Mapped[Optional[str]] = mapped_column(String(64))
    feature_config_hash: Mapped[Optional[str]] = mapped_column(String(64))
    feature_count: Mapped[Optional[int]] = mapped_column(Integer)
    feature_names: Mapped[Optional[list]] = mapped_column(JSONB)
    hyperparameters: Mapped[Optional[dict]] = mapped_column(JSONB)
    training_metrics: Mapped[Optional[dict]] = mapped_column(JSONB)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(1024))
    artifact_checksum: Mapped[Optional[str]] = mapped_column(String(64))
    git_commit: Mapped[Optional[str]] = mapped_column(String(40))
    training_seed: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    # draft|trained|evaluated|approved|deployed|archived
    known_limitations: Mapped[Optional[str]] = mapped_column(Text)
    trained_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    deployments = relationship("ModelDeployment", back_populates="model")
    predictions = relationship("Prediction", back_populates="model")

    __table_args__ = (
        Index("ix_models_status", "status"),
        UniqueConstraint("name", "version"),
    )


class ModelDeployment(Base):
    __tablename__ = "model_deployments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    model_id: Mapped[str] = mapped_column(String(36), ForeignKey("models.id"))
    environment: Mapped[str] = mapped_column(String(50), default="production")
    deployed_by: Mapped[Optional[str]] = mapped_column(String(36))
    deployed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    retired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    rollback_model_id: Mapped[Optional[str]] = mapped_column(String(36))

    model = relationship("MLModel", back_populates="deployments")


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id"))
    model_id: Mapped[str] = mapped_column(String(36), ForeignKey("models.id"))
    predicted_label: Mapped[str] = mapped_column(String(100))
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    probabilities: Mapped[Optional[dict]] = mapped_column(JSONB)
    feature_config_hash: Mapped[Optional[str]] = mapped_column(String(64))
    inference_ms: Mapped[Optional[float]] = mapped_column(Float)
    is_ood_warning: Mapped[bool] = mapped_column(Boolean, default=False)
    ood_score: Mapped[Optional[float]] = mapped_column(Float)
    window_index: Mapped[Optional[int]] = mapped_column(Integer)
    window_level: Mapped[str] = mapped_column(String(20), default="recording")
    # recording|window
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    recording = relationship("Recording", back_populates="predictions")
    model = relationship("MLModel", back_populates="predictions")

    __table_args__ = (
        Index("ix_predictions_recording", "recording_id"),
        Index("ix_predictions_model", "model_id"),
        Index("ix_predictions_created", "created_at"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Experiments
# ─────────────────────────────────────────────────────────────────────────────

class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text)
    task_type: Mapped[str] = mapped_column(String(100))
    dataset_key: Mapped[Optional[str]] = mapped_column(String(100))
    feature_config_hash: Mapped[Optional[str]] = mapped_column(String(64))
    split_strategy: Mapped[Optional[str]] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(50), default="pending")
    created_by: Mapped[Optional[str]] = mapped_column(String(36))
    git_commit: Mapped[Optional[str]] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    runs = relationship("ExperimentRun", back_populates="experiment")


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    experiment_id: Mapped[str] = mapped_column(String(36), ForeignKey("experiments.id"))
    model_name: Mapped[str] = mapped_column(String(255))
    hyperparameters: Mapped[Optional[dict]] = mapped_column(JSONB)
    seed: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    experiment = relationship("Experiment", back_populates="runs")
    metrics = relationship("ExperimentMetric", back_populates="run")


class ExperimentMetric(Base):
    __tablename__ = "experiment_metrics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("experiment_runs.id"))
    metric_name: Mapped[str] = mapped_column(String(100))
    metric_value: Mapped[Optional[float]] = mapped_column(Float)
    step: Mapped[Optional[int]] = mapped_column(Integer)
    split: Mapped[Optional[str]] = mapped_column(String(50))  # train|val|test|cv_fold_N
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    run = relationship("ExperimentRun", back_populates="metrics")

    __table_args__ = (
        Index("ix_metrics_run", "run_id"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Incidents & Alerts
# ─────────────────────────────────────────────────────────────────────────────

class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("organizations.id"))
    recording_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("recordings.id"))
    prediction_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("predictions.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    anomaly_score: Mapped[Optional[float]] = mapped_column(Float)
    anomaly_type: Mapped[str] = mapped_column(String(100), default="acoustic_anomaly")
    # acoustic_anomaly|suspected_leak|sensor_fault|...
    detection_method: Mapped[Optional[str]] = mapped_column(String(100))
    # isolation_forest|one_class_svm|ml_model|threshold
    is_confirmed_leak: Mapped[bool] = mapped_column(Boolean, default=False)
    # Requires physical evidence — never set automatically
    notes: Mapped[Optional[str]] = mapped_column(Text)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_anomaly_org", "organization_id"),
        Index("ix_anomaly_device", "device_id"),
        Index("ix_anomaly_detected", "detected_at"),
    )


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id"))
    title: Mapped[str] = mapped_column(String(512))
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(100))
    # suspected_leakage|acoustic_anomaly|sensor_fault|device_offline|data_quality|processing_failure
    status: Mapped[str] = mapped_column(String(50), default="open")
    # open|acknowledged|investigating|resolved|dismissed
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    # low|medium|high|critical
    assigned_to: Mapped[Optional[str]] = mapped_column(String(36))
    related_recording_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("recordings.id"))
    related_device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    related_prediction_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("predictions.id"))
    anomaly_event_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("anomaly_events.id"))
    is_physically_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    # Physical evidence required — not set by ML
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text)
    evidence_attachments: Mapped[Optional[list]] = mapped_column(JSONB)
    extra_metadata: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_incidents_org", "organization_id"),
        Index("ix_incidents_status", "status"),
        Index("ix_incidents_created", "created_at"),
    )


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id"))
    incident_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("incidents.id"))
    alert_rule: Mapped[str] = mapped_column(String(255))
    severity: Mapped[str] = mapped_column(String(50), default="warning")
    # info|warning|error|critical
    title: Mapped[str] = mapped_column(String(512))
    message: Mapped[Optional[str]] = mapped_column(Text)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(36))
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    dedup_key: Mapped[Optional[str]] = mapped_column(String(255))
    cooldown_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    source_event: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_alerts_org", "organization_id"),
        Index("ix_alerts_dedup", "dedup_key"),
        Index("ix_alerts_created", "created_at"),
    )


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"))
    alert_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("alerts.id"))
    incident_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("incidents.id"))
    channel: Mapped[str] = mapped_column(String(50), default="in_app")
    title: Mapped[str] = mapped_column(String(512))
    body: Mapped[Optional[str]] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_notifications_user", "user_id"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Maintenance
# ─────────────────────────────────────────────────────────────────────────────

class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id"))
    incident_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("incidents.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    description: Mapped[str] = mapped_column(Text)
    performed_by: Mapped[Optional[str]] = mapped_column(String(255))
    work_order: Mapped[Optional[str]] = mapped_column(String(255))
    outcome: Mapped[Optional[str]] = mapped_column(Text)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# ─────────────────────────────────────────────────────────────────────────────
# Research & Benchmarks
# ─────────────────────────────────────────────────────────────────────────────

class ResearchArtifact(Base):
    __tablename__ = "research_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255))
    artifact_type: Mapped[str] = mapped_column(String(100))
    # figure|table|csv|json|zip|tex
    file_path: Mapped[Optional[str]] = mapped_column(String(1024))
    storage_bucket: Mapped[Optional[str]] = mapped_column(String(255))
    storage_path: Mapped[Optional[str]] = mapped_column(String(1024))
    experiment_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("experiments.id"))
    content_hash: Mapped[Optional[str]] = mapped_column(String(64))
    provenance: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class BenchmarkRun(Base):
    __tablename__ = "benchmark_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    benchmark_name: Mapped[str] = mapped_column(String(255))
    environment: Mapped[Optional[dict]] = mapped_column(JSONB)
    results: Mapped[Optional[dict]] = mapped_column(JSONB)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# ─────────────────────────────────────────────────────────────────────────────
# Audit & System Events
# ─────────────────────────────────────────────────────────────────────────────

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(36))
    organization_id: Mapped[Optional[str]] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(255))
    resource_type: Mapped[Optional[str]] = mapped_column(String(100))
    resource_id: Mapped[Optional[str]] = mapped_column(String(36))
    request_id: Mapped[Optional[str]] = mapped_column(String(36))
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    user_agent: Mapped[Optional[str]] = mapped_column(String(512))
    changes: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_audit_user", "user_id"),
        Index("ix_audit_org", "organization_id"),
        Index("ix_audit_created", "created_at"),
    )


class SystemEvent(Base):
    __tablename__ = "system_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_now)
    event_type: Mapped[str] = mapped_column(String(255))
    service: Mapped[Optional[str]] = mapped_column(String(100))
    severity: Mapped[str] = mapped_column(String(50), default="info")
    message: Mapped[Optional[str]] = mapped_column(Text)
    details: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_sysevents_type", "event_type"),
        Index("ix_sysevents_created", "created_at"),
    )
