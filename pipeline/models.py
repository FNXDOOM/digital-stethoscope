"""
Pydantic models for the recording manifest schema.

All nullable fields default to None. Never fabricate metadata —
populate only from verified file inspection and filename parsing.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class FileFormat(str, Enum):
    WAV = "wav"
    FLAC = "flac"
    CSV = "csv"
    XLSX = "xlsx"
    TXT = "txt"
    RAW = "raw"
    UNKNOWN = "unknown"


class CanonicalLabel(str, Enum):
    LEAK = "leak"
    NORMAL = "normal"
    ENVIRONMENTAL_NOISE = "environmental_noise"
    UNKNOWN = "unknown"


class SensorModality(str, Enum):
    HYDROPHONE = "hydrophone"
    NOISE_LOGGER = "noise_logger"
    MEMS_ACCELEROMETER = "mems_accelerometer"
    ACCELEROMETER = "accelerometer"
    DYNAMIC_PRESSURE = "dynamic_pressure"
    UNKNOWN = "unknown"


class ValidationStatus(str, Enum):
    VALID = "valid"
    QUARANTINED = "quarantined"
    PENDING = "pending"
    PARSE_ERROR = "parse_error"


class MetadataQuality(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    MINIMAL = "minimal"


class RecordingRecord(BaseModel):
    """
    One row in the recording manifest.
    Every field that cannot be determined from the actual file is None.
    """

    # Identity
    recording_id: str = Field(..., description="Globally unique ID: {dataset_id}_{sha256[:12]}")
    dataset_id: str = Field(..., description="dongguan | hong_kong | experimental_testbed | ds_piezobench")
    dataset_version: Optional[str] = None
    source_doi: Optional[str] = None

    # File
    source_file: str = Field(..., description="Absolute or repo-relative path to the original file")
    file_sha256: Optional[str] = None
    file_format: FileFormat = FileFormat.UNKNOWN
    file_size: Optional[int] = None  # bytes

    # Labels
    original_label: Optional[str] = None
    canonical_label: CanonicalLabel = CanonicalLabel.UNKNOWN

    # Sensor
    sensor_modality: SensorModality = SensorModality.UNKNOWN
    sensor_model: Optional[str] = None
    measurement_unit: Optional[str] = None

    # Signal
    sampling_rate_hz: Optional[int] = None
    sample_count: Optional[int] = None
    channel_count: Optional[int] = None
    duration_seconds: Optional[float] = None

    # Physical / experimental
    pipe_material: Optional[str] = None
    pipe_diameter_mm: Optional[float] = None
    wall_thickness_mm: Optional[float] = None
    pressure_mpa: Optional[float] = None
    flow_rate: Optional[str] = None
    leak_flow_rate: Optional[str] = None
    environmental_condition: Optional[str] = None

    # Grouping (critical for leakage-safe splits)
    recording_session_id: Optional[str] = None
    original_recording_id: Optional[str] = None
    site_id: Optional[str] = None
    group_id: Optional[str] = None

    # Quality
    metadata_quality: MetadataQuality = MetadataQuality.MINIMAL
    validation_status: ValidationStatus = ValidationStatus.PENDING

    # Provenance
    license: Optional[str] = None
    provenance: Optional[str] = None

    model_config = {"use_enum_values": True}


class ParseError(BaseModel):
    """Logged when a file cannot be parsed (not quarantined — different from quality failure)."""
    source_file: str
    dataset_id: str
    error_type: str
    error_message: str


class QualityIssue(BaseModel):
    recording_id: str
    issue_type: str
    severity: str  # "warning" | "critical"
    description: str
    value: Optional[str] = None


class QualityReport(BaseModel):
    recording_id: str
    source_file: str
    is_empty: bool = False
    is_corrupt: bool = False
    is_constant: bool = False
    is_clipped: bool = False
    has_nan_inf: bool = False
    channel_count_ok: bool = True
    duration_ok: bool = True
    quality_score: float = 1.0  # 0.0–1.0
    issues: list[QualityIssue] = Field(default_factory=list)
    quarantine: bool = False
    quarantine_reason: Optional[str] = None


class DuplicateReport(BaseModel):
    recording_id_a: str
    recording_id_b: str
    duplicate_type: str  # "exact" | "near"
    similarity_score: Optional[float] = None
    shared_sha256: Optional[str] = None
