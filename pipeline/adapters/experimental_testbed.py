"""
Experimental Testbed Water Network Adapter
DOI: 10.17632/xw44wv2g88.2

RAW binary format (from publisher-supplied conversion script):
  channels=1, samplerate=8000, subtype='PCM_32', endian='LITTLE'
  Decoded via soundfile.read(path, channels=1, samplerate=8000,
                              subtype='PCM_32', endian='LITTLE')

Folder layout (after extraction under datasets/raw/experimental_testbed/):
  hydrophones/
    {label}/    e.g. LC, CC, GL, OL, NL
  accelerometers/
    {label}/
  dynamic_pressure/
    {label}/

Label map:
  LC  → leak (leak corner)
  CC  → leak (cross connection)
  GL  → leak (ground leak)
  OL  → leak (open leak)
  NL  → normal (no leak)

WAV files (if present post-extraction) are also supported.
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

# Publisher-confirmed RAW parameters
_RAW_SAMPLERATE = 8000
_RAW_CHANNELS = 1
_RAW_SUBTYPE = "PCM_32"
_RAW_ENDIAN = "LITTLE"

_LABEL_MAP: dict[str, tuple[str, CanonicalLabel]] = {
    "lc": ("LC", CanonicalLabel.LEAK),
    "cc": ("CC", CanonicalLabel.LEAK),
    "gl": ("GL", CanonicalLabel.LEAK),
    "ol": ("OL", CanonicalLabel.LEAK),
    "nl": ("NL", CanonicalLabel.NORMAL),
}

_MODALITY_MAP: dict[str, SensorModality] = {
    "hydrophone": SensorModality.HYDROPHONE,
    "accelerometer": SensorModality.ACCELEROMETER,
    "dynamic_pressure": SensorModality.DYNAMIC_PRESSURE,
}


class ExperimentalTestbedAdapter(BaseAdapter):
    dataset_id = "experimental_testbed"
    dataset_version = "2"
    source_doi = "10.17632/xw44wv2g88.2"
    license = "CC BY 4.0"

    def discover(self) -> Iterator[RecordingRecord | ParseError]:
        for path in self.iter_files(extensions={".raw", ".wav", ".flac"}):
            try:
                yield self._parse_file(path)
            except Exception as exc:
                logger.error("Parse error %s: %s", path, exc)
                yield ParseError(
                    source_file=str(path),
                    dataset_id=self.dataset_id,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )

    def read_signal(self, path: Path) -> Tuple[np.ndarray, int]:
        if path.suffix.lower() == ".raw":
            return self._read_raw(path)
        signal, sr = sf.read(str(path), always_2d=False)
        return signal, int(sr)

    def _read_raw(self, path: Path) -> Tuple[np.ndarray, int]:
        """
        Decode using the publisher-supplied parameters.
        Never guess format or sampling rate for RAW files.
        """
        signal_data = sf.read(
            str(path),
            channels=_RAW_CHANNELS,
            samplerate=_RAW_SAMPLERATE,
            subtype=_RAW_SUBTYPE,
            endian=_RAW_ENDIAN,
        )
        signal = signal_data[0]
        return np.asarray(signal, dtype=np.float64), _RAW_SAMPLERATE

    def _parse_file(self, path: Path) -> RecordingRecord:
        sha = self.sha256(path)
        recording_id = self.make_recording_id(self.dataset_id, sha)

        # Infer modality from parent folder
        modality = self._infer_modality(path)

        # Infer label from folder name matching label codes
        original_label, canonical_label = self._infer_label(path)

        # Signal info
        is_raw = path.suffix.lower() == ".raw"
        if is_raw:
            # RAW: use publisher-confirmed parameters without decoding full signal
            sampling_rate_hz = _RAW_SAMPLERATE
            channel_count = _RAW_CHANNELS
            # Estimate sample count from file size: PCM_32 = 4 bytes/sample
            file_size = path.stat().st_size
            sample_count = file_size // 4
            duration_seconds = round(sample_count / sampling_rate_hz, 6) if sampling_rate_hz else None
        else:
            try:
                info = sf.info(str(path))
                sampling_rate_hz = int(info.samplerate)
                sample_count = info.frames
                channel_count = info.channels
                duration_seconds = round(info.duration, 6)
            except Exception as exc:
                raise ValueError(f"Cannot read audio info: {exc}") from exc
            file_size = path.stat().st_size

        # Group: session = experiment folder (parent of label folder)
        # Path: .../{modality}/{label}/{filename}
        # Session is the grandparent directory name or the experiment identifier in the filename
        session_id = self._infer_session(path)

        return RecordingRecord(
            recording_id=recording_id,
            dataset_id=self.dataset_id,
            dataset_version=self.dataset_version,
            source_doi=self.source_doi,
            source_file=str(path),
            file_sha256=sha,
            file_format=FileFormat.RAW if is_raw else FileFormat.WAV,
            file_size=file_size,
            original_label=original_label,
            canonical_label=canonical_label,
            sensor_modality=modality,
            measurement_unit=(
                "Pa" if modality == SensorModality.HYDROPHONE
                else "m/s^2" if modality == SensorModality.ACCELEROMETER
                else "Pa" if modality == SensorModality.DYNAMIC_PRESSURE
                else None
            ),
            sampling_rate_hz=sampling_rate_hz,
            sample_count=sample_count,
            channel_count=channel_count,
            duration_seconds=duration_seconds,
            recording_session_id=session_id,
            group_id=session_id or recording_id,
            metadata_quality=(
                MetadataQuality.COMPLETE if original_label != "unknown" and modality != SensorModality.UNKNOWN
                else MetadataQuality.PARTIAL if original_label != "unknown" or modality != SensorModality.UNKNOWN
                else MetadataQuality.MINIMAL
            ),
            validation_status=ValidationStatus.PENDING,
            license=self.license,
            provenance=(
                f"Mendeley DOI:{self.source_doi}; "
                f"RAW params: samplerate={_RAW_SAMPLERATE},subtype={_RAW_SUBTYPE},endian={_RAW_ENDIAN}"
                if is_raw else f"Mendeley DOI:{self.source_doi}"
            ),
        )

    def _infer_modality(self, path: Path) -> SensorModality:
        parts = [p.lower() for p in path.parts]
        for part in parts:
            for key, modality in _MODALITY_MAP.items():
                if key in part:
                    return modality
        return SensorModality.UNKNOWN

    def _infer_label(self, path: Path) -> tuple[str, CanonicalLabel]:
        for part in path.parts:
            key = part.strip().lower()
            if key in _LABEL_MAP:
                return _LABEL_MAP[key]
            # Also check the filename stem itself
        stem_key = path.stem.strip().lower()[:2]
        if stem_key in _LABEL_MAP:
            return _LABEL_MAP[stem_key]
        return "unknown", CanonicalLabel.UNKNOWN

    def _infer_session(self, path: Path) -> str | None:
        """
        Group simultaneously-recorded signals. For the testbed dataset,
        files in the same label+modality folder recorded together share a numeric
        prefix or experiment index in the filename.
        Extract it as the session identifier.
        """
        # Try to extract a numeric experiment prefix from the stem
        m = re.match(r"^(?P<session>\d+)", path.stem)
        if m:
            label_folder = path.parent.name
            return f"testbed_{label_folder}_{m.group('session')}"
        return f"testbed_{path.parent.name}"
