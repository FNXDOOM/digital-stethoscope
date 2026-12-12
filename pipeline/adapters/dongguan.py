"""
Dongguan Acoustic Leakage Dataset Adapter
DOI: 10.5281/zenodo.18631450

Folder layout (after placement under datasets/raw/dongguan/):
  leak/                 → original_label=leak,         canonical_label=leak
  no_leak/              → original_label=no_leak,       canonical_label=normal
  environmental_noise/  → original_label=<noise_class>, canonical_label=environmental_noise

Filename convention observed in the dataset:
  {material}-{region}-{device}_{index}-{window}.wav
  e.g. "ductile iron-NA-noise logger_0-1.wav"

Fields derived from filename where parseable; null otherwise.
"""

from __future__ import annotations

import logging
import re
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

# Regex for the observed filename pattern:
# e.g. "ductile iron-NA-noise logger_0-1.wav"
# Groups: material, region, device, index, window
_FILENAME_RE = re.compile(
    r"^(?P<material>.+?)-(?P<region>[^-]+)-(?P<device>.+?)_(?P<index>\d+)-(?P<window>\d+)$",
    re.IGNORECASE,
)

_LABEL_TO_CANONICAL = {
    "leak": CanonicalLabel.LEAK,
    "no_leak": CanonicalLabel.NORMAL,
    "environmental_noise": CanonicalLabel.ENVIRONMENTAL_NOISE,
}

_DEVICE_TO_MODALITY = {
    "noise logger": SensorModality.NOISE_LOGGER,
    "hydrophone": SensorModality.HYDROPHONE,
    "accelerometer": SensorModality.ACCELEROMETER,
}


class DongguanAdapter(BaseAdapter):
    dataset_id = "dongguan"
    dataset_version = "1"
    source_doi = "10.5281/zenodo.18631450"
    license = "CC BY 4.0"

    # Expected label subfolder names
    _LABEL_FOLDERS = {"leak", "no_leak", "environmental_noise"}

    def discover(self) -> Iterator[RecordingRecord | ParseError]:
        for wav_path in self.iter_files(extensions={".wav"}):
            try:
                yield self._parse_file(wav_path)
            except Exception as exc:
                logger.error("Parse error %s: %s", wav_path, exc)
                yield ParseError(
                    source_file=str(wav_path),
                    dataset_id=self.dataset_id,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )

    def read_signal(self, path: Path) -> Tuple[np.ndarray, int]:
        signal, sr = sf.read(str(path), always_2d=False)
        return signal, int(sr)

    def _parse_file(self, path: Path) -> RecordingRecord:
        sha = self.sha256(path)
        recording_id = self.make_recording_id(self.dataset_id, sha)

        # Determine label from parent folder hierarchy
        original_label, canonical_label = self._infer_label(path)

        # Parse filename
        stem = path.stem
        m = _FILENAME_RE.match(stem)
        pipe_material: str | None = None
        region: str | None = None
        sensor_modality = SensorModality.UNKNOWN
        sensor_device_str: str | None = None
        env_condition: str | None = None

        if m:
            pipe_material = m.group("material").strip().lower()
            region = m.group("region").strip()
            sensor_device_str = m.group("device").strip().lower()
            sensor_modality = self._infer_modality(sensor_device_str)
        else:
            # Environmental noise files have a different naming pattern:
            # e.g. "alarm_1-NA-noise logger_0-1.wav"
            # Try extracting noise class from first segment
            noise_m = re.match(r"^(?P<noise_class>[a-z_]+)_\d+", stem, re.IGNORECASE)
            if noise_m:
                env_condition = noise_m.group("noise_class")

        # Read signal to get verified sampling rate / sample count
        try:
            info = sf.info(str(path))
            sampling_rate_hz = int(info.samplerate)
            sample_count = info.frames
            channel_count = info.channels
            duration_seconds = round(info.duration, 6)
        except Exception as exc:
            raise ValueError(f"Cannot read audio info: {exc}") from exc

        # Metadata completeness scoring
        known_fields = sum([
            pipe_material is not None,
            region is not None,
            sensor_modality != SensorModality.UNKNOWN,
        ])
        metadata_quality = (
            MetadataQuality.COMPLETE if known_fields == 3
            else MetadataQuality.PARTIAL if known_fields >= 1
            else MetadataQuality.MINIMAL
        )

        # Group by session: filename root (strip window suffix)
        group_id = f"dongguan_{stem.rsplit('-', 1)[0]}" if m else f"dongguan_{stem}"

        return RecordingRecord(
            recording_id=recording_id,
            dataset_id=self.dataset_id,
            dataset_version=self.dataset_version,
            source_doi=self.source_doi,
            source_file=str(path),
            file_sha256=sha,
            file_format=FileFormat.WAV,
            file_size=path.stat().st_size,
            original_label=original_label,
            canonical_label=canonical_label,
            sensor_modality=sensor_modality,
            measurement_unit="Pa" if sensor_modality == SensorModality.HYDROPHONE else None,
            sampling_rate_hz=sampling_rate_hz,
            sample_count=sample_count,
            channel_count=channel_count,
            duration_seconds=duration_seconds,
            pipe_material=pipe_material,
            environmental_condition=env_condition,
            group_id=group_id,
            metadata_quality=metadata_quality,
            validation_status=ValidationStatus.PENDING,
            license=self.license,
            provenance=f"Zenodo DOI:{self.source_doi}",
        )

    def _infer_label(self, path: Path) -> tuple[str, CanonicalLabel]:
        """Walk up the directory hierarchy (not the filename) to find a label folder."""
        for part in reversed(path.parent.parts):
            part_lower = part.lower().replace(" ", "_")
            if part_lower in _LABEL_TO_CANONICAL:
                return part_lower, _LABEL_TO_CANONICAL[part_lower]
            if "no" in part_lower and "leak" in part_lower:
                return "no_leak", CanonicalLabel.NORMAL
            if "leak" in part_lower and "no" not in part_lower and "acoustic" in part_lower:
                return "leak", CanonicalLabel.LEAK
            # Only match noise/environmental on directory names, never filename
            if "environmental" in part_lower or (
                "noise" in part_lower and "logger" not in part_lower
            ):
                return "environmental_noise", CanonicalLabel.ENVIRONMENTAL_NOISE
        return "unknown", CanonicalLabel.UNKNOWN

    @staticmethod
    def _infer_modality(device_str: str) -> SensorModality:
        for key, modality in _DEVICE_TO_MODALITY.items():
            if key in device_str:
                return modality
        return SensorModality.UNKNOWN
