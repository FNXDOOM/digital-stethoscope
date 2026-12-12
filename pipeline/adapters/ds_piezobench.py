"""
DS-PiezoBench Custom Recording Adapter

Expects each recording to have a JSON sidecar file:
  {recording_stem}.meta.json

Required sidecar fields:
  sampling_rate_hz: int
  sensor_id: str
  session_id: str

Optional sidecar fields:
  sensor_model, pipe_material, pipe_diameter_mm, wall_thickness_mm,
  pressure_mpa, flow_rate, leak_flow_rate, environmental_condition,
  original_label, notes

Files without a sidecar are logged as ParseErrors and are NOT processed.
This is intentional: DS-PiezoBench recordings require supervised metadata entry.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Iterator, Tuple

import numpy as np
import soundfile as sf

from pipeline.adapters.base import BaseAdapter
from pipeline.models import (
    CanonicalLabel,
    FileFormat,
    MetadataQuality,
    ParseError,
    RecordingRecord,
    SensorModality,
    ValidationStatus,
)

logger = logging.getLogger(__name__)

_LABEL_TO_CANONICAL = {
    "leak": CanonicalLabel.LEAK,
    "no_leak": CanonicalLabel.NORMAL,
    "normal": CanonicalLabel.NORMAL,
    "environmental_noise": CanonicalLabel.ENVIRONMENTAL_NOISE,
}

_REQUIRED_SIDECAR_FIELDS = {"sampling_rate_hz", "sensor_id", "session_id"}


class DSPiezoBenchAdapter(BaseAdapter):
    dataset_id = "ds_piezobench"
    dataset_version = "1"
    source_doi = None  # Custom dataset — no public DOI
    license = "Proprietary — Digital Stethoscope 2.0 Research"

    def discover(self) -> Iterator[RecordingRecord | ParseError]:
        for path in self.iter_files(extensions={".wav", ".flac"}):
            meta_path = path.with_suffix(".meta.json")
            if not meta_path.exists():
                yield ParseError(
                    source_file=str(path),
                    dataset_id=self.dataset_id,
                    error_type="MissingSidecar",
                    error_message=(
                        f"Required sidecar {meta_path.name} not found. "
                        "DS-PiezoBench recordings require a .meta.json sidecar with "
                        "sampling_rate_hz, sensor_id, and session_id."
                    ),
                )
                continue
            try:
                yield self._parse_file(path, meta_path)
            except Exception as exc:
                logger.error("Parse error %s: %s", path, exc)
                yield ParseError(
                    source_file=str(path),
                    dataset_id=self.dataset_id,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )

    def read_signal(self, path: Path) -> Tuple[np.ndarray, int]:
        signal, sr = sf.read(str(path), always_2d=False)
        return signal, int(sr)

    def _parse_file(self, path: Path, meta_path: Path) -> RecordingRecord:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        # Validate required fields
        missing = _REQUIRED_SIDECAR_FIELDS - set(meta.keys())
        if missing:
            raise ValueError(f"Sidecar missing required fields: {missing}")

        sha = self.sha256(path)
        recording_id = self.make_recording_id(self.dataset_id, sha)

        original_label = meta.get("original_label", "unknown")
        canonical_label = _LABEL_TO_CANONICAL.get(
            str(original_label).lower(), CanonicalLabel.UNKNOWN
        )

        try:
            info = sf.info(str(path))
            sr_actual = int(info.samplerate)
            sample_count = info.frames
            channel_count = info.channels
            duration_seconds = round(info.duration, 6)
        except Exception as exc:
            raise ValueError(f"Cannot read audio info: {exc}") from exc

        # Cross-check sidecar sampling rate against file header
        sr_declared = int(meta["sampling_rate_hz"])
        if sr_actual != sr_declared:
            logger.warning(
                "Sampling rate mismatch in %s: sidecar=%d, file header=%d. "
                "Using file header value.",
                path.name, sr_declared, sr_actual,
            )

        # Count declared fields for quality scoring
        optional_fields = [
            "sensor_model", "pipe_material", "pipe_diameter_mm",
            "wall_thickness_mm", "pressure_mpa", "flow_rate",
        ]
        filled = sum(1 for f in optional_fields if meta.get(f) is not None)
        metadata_quality = (
            MetadataQuality.COMPLETE if filled >= 5
            else MetadataQuality.PARTIAL if filled >= 2
            else MetadataQuality.MINIMAL
        )

        return RecordingRecord(
            recording_id=recording_id,
            dataset_id=self.dataset_id,
            dataset_version=self.dataset_version,
            source_doi=None,
            source_file=str(path),
            file_sha256=sha,
            file_format=FileFormat.WAV if path.suffix.lower() == ".wav" else FileFormat.FLAC,
            file_size=path.stat().st_size,
            original_label=original_label,
            canonical_label=canonical_label,
            sensor_modality=SensorModality.UNKNOWN,  # from sidecar if supplied
            sensor_model=meta.get("sensor_model"),
            measurement_unit=meta.get("measurement_unit"),
            sampling_rate_hz=sr_actual,
            sample_count=sample_count,
            channel_count=channel_count,
            duration_seconds=duration_seconds,
            pipe_material=meta.get("pipe_material"),
            pipe_diameter_mm=meta.get("pipe_diameter_mm"),
            wall_thickness_mm=meta.get("wall_thickness_mm"),
            pressure_mpa=meta.get("pressure_mpa"),
            flow_rate=str(meta["flow_rate"]) if meta.get("flow_rate") is not None else None,
            leak_flow_rate=str(meta["leak_flow_rate"]) if meta.get("leak_flow_rate") is not None else None,
            environmental_condition=meta.get("environmental_condition"),
            recording_session_id=str(meta["session_id"]),
            site_id=meta.get("site_id"),
            group_id=str(meta["session_id"]),
            metadata_quality=metadata_quality,
            validation_status=ValidationStatus.PENDING,
            license=self.license,
            provenance="DS-PiezoBench custom hardware recording",
        )
