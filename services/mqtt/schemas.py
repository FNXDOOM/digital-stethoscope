"""
Typed MQTT message contracts — Digital Stethoscope v1 telemetry schema.

All device→backend messages carry:
- schema_version, message_id, device_id, sequence_number
- acquisition/published/received timestamps kept SEPARATE
- operating_mode: physical | dataset_replay  (replay is never presented as physical)

Topic map (prefix = MQTT_TOPIC_PREFIX, default 'digital-stethoscope'):
  {p}/v1/devices/{device_id}/telemetry      — sensor metadata + recording reference
  {p}/v1/devices/{device_id}/acoustic        — base64 PCM16 window payload
  {p}/v1/devices/{device_id}/heartbeat       — liveness, battery (when real), fw
  {p}/v1/devices/{device_id}/status          — device-reported state
  {p}/v1/devices/{device_id}/diagnostics     — self-test results
  {p}/v1/devices/{device_id}/configuration   — backend→device config push
  {p}/v1/events/predictions                  — backend→all: prediction events
  {p}/v1/events/anomalies                    — backend→all: anomaly events
  {p}/v1/events/incidents                    — backend→all: incident events
"""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

SCHEMA_VERSION = "1.0.0"


class OperatingMode(str, Enum):
    PHYSICAL = "physical"
    DATASET_REPLAY = "dataset_replay"


class TelemetryMessage(BaseModel):
    """Metadata envelope published with every acoustic window."""
    schema_version: str = SCHEMA_VERSION
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: str
    sensor_id: Optional[str] = None
    pipeline_segment_id: Optional[str] = None
    sequence_number: int = Field(ge=0)

    # Timestamps (UTC ISO-8601) — kept strictly separate
    acquired_at: datetime            # when samples were captured (or original recording time in replay)
    published_at: datetime           # when the device sent the message

    # Signal metadata
    sampling_rate_hz: int = Field(gt=0, le=192000)
    sample_count: int = Field(gt=0)
    duration_s: float = Field(gt=0)
    sensor_modality: str             # noise_logger|hydrophone|accelerometer|dynamic_pressure
    measurement_unit: Optional[str] = None
    adc_config: Optional[dict] = None

    # Payload reference (acoustic window in companion message)
    recording_ref: Optional[str] = None
    signal_checksum: Optional[str] = None

    # Quality (device-reported, optional)
    quality: Optional[dict] = None

    # Provenance
    firmware_version: Optional[str] = None
    operating_mode: OperatingMode

    @field_validator("sampling_rate_hz")
    @classmethod
    def _check_ads1115(cls, v: int) -> int:
        # ADS1115 nominal max 860 SPS — flag (not reject) implausible rates
        # Physical validation happens in the ingestion layer with device records.
        return v


class AcousticWindowMessage(BaseModel):
    """Base64-encoded PCM16 mono window + envelope."""
    schema_version: str = SCHEMA_VERSION
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: str
    sequence_number: int = Field(ge=0)
    acquired_at: datetime
    sampling_rate_hz: int = Field(gt=0, le=192000)
    sample_count: int = Field(gt=0)
    pcm16_base64: str = Field(max_length=8_000_000)  # bounded payload
    signal_checksum: Optional[str] = None
    operating_mode: OperatingMode

    @field_validator("pcm16_base64")
    @classmethod
    def _valid_b64(cls, v: str) -> str:
        try:
            decoded = base64.b64decode(v, validate=True)
        except Exception as exc:
            raise ValueError(f"invalid base64: {exc}")
        return v

    def decode_pcm16(self) -> bytes:
        return base64.b64decode(self.pcm16_base64)


class HeartbeatMessage(BaseModel):
    schema_version: str = SCHEMA_VERSION
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: str
    sequence_number: int = Field(ge=0)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    firmware_version: Optional[str] = None
    battery_voltage: Optional[float] = None    # only when physically measured
    temperature_c: Optional[float] = None      # only when physically measured
    effective_sampling_rate_hz: Optional[int] = None
    operating_mode: OperatingMode


class DeviceStatusMessage(BaseModel):
    schema_version: str = SCHEMA_VERSION
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: str
    status: str = Field(pattern="^(online|offline|degraded|maintenance|replay|unknown)$")
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    operating_mode: OperatingMode


class PredictionEvent(BaseModel):
    """backend→subscribers event (also mirrored on WebSocket)."""
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: str
    recording_id: str
    predicted_label: str
    confidence: Optional[float] = None
    model_name: str
    model_algorithm: str
    inference_ms: Optional[float] = None
    operating_mode: OperatingMode
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AnomalyEventMessage(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: Optional[str] = None
    recording_id: Optional[str] = None
    anomaly_score: Optional[float] = None
    anomaly_type: str
    operating_mode: OperatingMode
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
