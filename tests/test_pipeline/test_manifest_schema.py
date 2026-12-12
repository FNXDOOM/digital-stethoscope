"""Tests for RecordingRecord schema validation."""
import pytest
from pipeline.models import (
    RecordingRecord, CanonicalLabel, SensorModality,
    FileFormat, ValidationStatus, MetadataQuality
)


class TestRecordingRecordSchema:
    def test_minimal_valid_record(self):
        r = RecordingRecord(
            recording_id="dongguan_abc123def456",
            dataset_id="dongguan",
            source_file="/data/rec.wav",
        )
        assert r.recording_id == "dongguan_abc123def456"
        assert r.canonical_label == CanonicalLabel.UNKNOWN
        assert r.validation_status == ValidationStatus.PENDING

    def test_null_defaults(self):
        r = RecordingRecord(recording_id="x", dataset_id="y", source_file="/f")
        assert r.sampling_rate_hz is None
        assert r.pipe_material is None
        assert r.group_id is None

    def test_enum_values(self):
        r = RecordingRecord(
            recording_id="x",
            dataset_id="y",
            source_file="/f",
            canonical_label=CanonicalLabel.LEAK,
            sensor_modality=SensorModality.HYDROPHONE,
            file_format=FileFormat.WAV,
            validation_status=ValidationStatus.VALID,
        )
        assert r.canonical_label == "leak"
        assert r.sensor_modality == "hydrophone"

    def test_model_dump_serializable(self):
        import json
        r = RecordingRecord(recording_id="x", dataset_id="y", source_file="/f", sampling_rate_hz=8000)
        data = r.model_dump()
        json.dumps(data)  # must not raise

    def test_all_manifest_fields_present(self):
        required_fields = [
            "recording_id", "dataset_id", "dataset_version", "source_doi",
            "source_file", "file_sha256", "file_format", "file_size",
            "original_label", "canonical_label", "sensor_modality", "sensor_model",
            "measurement_unit", "sampling_rate_hz", "sample_count", "channel_count",
            "duration_seconds", "pipe_material", "pipe_diameter_mm", "wall_thickness_mm",
            "pressure_mpa", "flow_rate", "leak_flow_rate", "environmental_condition",
            "recording_session_id", "original_recording_id", "site_id", "group_id",
            "metadata_quality", "validation_status", "license", "provenance",
        ]
        r = RecordingRecord(recording_id="x", dataset_id="y", source_file="/f")
        d = r.model_dump()
        for field in required_fields:
            assert field in d, f"Missing manifest field: {field}"
