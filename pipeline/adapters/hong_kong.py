"""
Hong Kong Acoustic Water Distribution Dataset Adapter
DOI: 10.17632/hkn8mxcjyz.1

Folder layout (after placement under datasets/raw/hong_kong/):
  hydrophones/
    Leak/      → canonical_label=leak
    No-Leak/   → canonical_label=normal
  noise_loggers/
    Leak-Metal/     → canonical_label=leak, pipe_material=metal
    Leak-NonMetal/  → canonical_label=leak, pipe_material=non_metal
    NoLeak-Metal/   → canonical_label=normal, pipe_material=metal
    NoLeak-NonMetal/→ canonical_label=normal, pipe_material=non_metal
  mems_accelerometers/
    Leak/      → canonical_label=leak
    No-Leak/   → canonical_label=normal

Filename convention: {site}.{sensor_index}.{recording_index}.{time}.wav
e.g. "1.1.01.0330.wav" → site=1, sensor=1, index=01, time=0330

MEMS files are XLSX. Sampling rate must be inferred from timestamp column if present.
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

_FILENAME_WAV_RE = re.compile(
    r"^(?P<site>\d+)\.(?P<sensor>\d+)\.(?P<index>\d+)\.(?P<time>\d+)$"
)


class HongKongAdapter(BaseAdapter):
    dataset_id = "hong_kong"
    dataset_version = "1"
    source_doi = "10.17632/hkn8mxcjyz.1"
    license = "CC BY 4.0"

    def discover(self) -> Iterator[RecordingRecord | ParseError]:
        for path in self.iter_files(extensions={".wav", ".xlsx"}):
            try:
                if path.suffix.lower() == ".wav":
                    yield self._parse_wav(path)
                elif path.suffix.lower() == ".xlsx":
                    yield self._parse_xlsx(path)
            except Exception as exc:
                logger.error("Parse error %s: %s", path, exc)
                yield ParseError(
                    source_file=str(path),
                    dataset_id=self.dataset_id,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )

    def read_signal(self, path: Path) -> Tuple[np.ndarray, int]:
        if path.suffix.lower() == ".wav":
            signal, sr = sf.read(str(path), always_2d=False)
            return signal, int(sr)
        elif path.suffix.lower() == ".xlsx":
            return self._read_xlsx_signal(path)
        raise ValueError(f"Unsupported format: {path.suffix}")

    def _parse_wav(self, path: Path) -> RecordingRecord:
        sha = self.sha256(path)
        recording_id = self.make_recording_id(self.dataset_id, sha)
        modality = self._infer_modality(path)
        original_label, canonical_label, pipe_material = self._infer_label(path)
        site_id, session_id = self._parse_filename(path)

        try:
            info = sf.info(str(path))
            sr = int(info.samplerate)
            samples = info.frames
            channels = info.channels
            duration = round(info.duration, 6)
        except Exception as exc:
            raise ValueError(f"Cannot read audio info: {exc}") from exc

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
            sensor_modality=modality,
            sampling_rate_hz=sr,
            sample_count=samples,
            channel_count=channels,
            duration_seconds=duration,
            pipe_material=pipe_material,
            site_id=site_id,
            recording_session_id=session_id,
            group_id=session_id or recording_id,
            metadata_quality=MetadataQuality.PARTIAL if site_id else MetadataQuality.MINIMAL,
            validation_status=ValidationStatus.PENDING,
            license=self.license,
            provenance=f"Mendeley DOI:{self.source_doi}",
        )

    def _parse_xlsx(self, path: Path) -> RecordingRecord:
        """
        MEMS XLSX files. We read the file to count rows and attempt to infer
        the sampling rate from a timestamp column. We do NOT fabricate a sampling rate.
        """
        import pandas as pd

        sha = self.sha256(path)
        recording_id = self.make_recording_id(self.dataset_id, sha)
        original_label, canonical_label, pipe_material = self._infer_label(path)

        sr_hz: int | None = None
        sample_count: int | None = None

        try:
            df = pd.read_excel(str(path), nrows=5000)
            sample_count = len(df)
            # Try to infer sampling rate from first timestamp-like column
            for col in df.columns:
                if any(k in str(col).lower() for k in ("time", "t", "timestamp")):
                    try:
                        times = df[col].dropna().astype(float).values
                        if len(times) > 2:
                            diffs = np.diff(times)
                            median_dt = float(np.median(diffs))
                            if 0 < median_dt < 1.0:
                                sr_hz = int(round(1.0 / median_dt))
                    except Exception:
                        pass
                    break
        except Exception as exc:
            raise ValueError(f"Cannot read XLSX: {exc}") from exc

        site_id, session_id = self._parse_filename(path)

        return RecordingRecord(
            recording_id=recording_id,
            dataset_id=self.dataset_id,
            dataset_version=self.dataset_version,
            source_doi=self.source_doi,
            source_file=str(path),
            file_sha256=sha,
            file_format=FileFormat.XLSX,
            file_size=path.stat().st_size,
            original_label=original_label,
            canonical_label=canonical_label,
            sensor_modality=SensorModality.MEMS_ACCELEROMETER,
            sampling_rate_hz=sr_hz,  # null if not determinable
            sample_count=sample_count,
            channel_count=None,
            pipe_material=pipe_material,
            site_id=site_id,
            recording_session_id=session_id,
            group_id=session_id or recording_id,
            metadata_quality=MetadataQuality.PARTIAL if sr_hz else MetadataQuality.MINIMAL,
            validation_status=ValidationStatus.PENDING,
            license=self.license,
            provenance=f"Mendeley DOI:{self.source_doi}",
        )

    def _read_xlsx_signal(self, path: Path) -> Tuple[np.ndarray, int]:
        import pandas as pd

        df = pd.read_excel(str(path))
        # Return first numeric column as signal; sr is unknown → 0 sentinel
        for col in df.columns:
            try:
                arr = df[col].dropna().astype(float).values
                if len(arr) > 0:
                    return arr, 0  # 0 = unknown sampling rate
            except Exception:
                continue
        raise ValueError(f"No numeric column found in {path}")

    def _infer_modality(self, path: Path) -> SensorModality:
        parts_lower = [p.lower() for p in path.parts]
        if any("hydrophone" in p for p in parts_lower):
            return SensorModality.HYDROPHONE
        if any("noise" in p and "log" in p for p in parts_lower):
            return SensorModality.NOISE_LOGGER
        if any("mems" in p or "accelerom" in p for p in parts_lower):
            return SensorModality.MEMS_ACCELEROMETER
        return SensorModality.UNKNOWN

    def _infer_label(self, path: Path) -> tuple[str, CanonicalLabel, str | None]:
        parts_lower = [p.lower() for p in path.parts]
        canonical = CanonicalLabel.UNKNOWN
        original = "unknown"
        pipe_material: str | None = None

        for part in parts_lower:
            if "no" in part and "leak" in part:
                original = "no_leak"
                canonical = CanonicalLabel.NORMAL
            elif "leak" in part and "no" not in part:
                original = "leak"
                canonical = CanonicalLabel.LEAK

            if "metal" in part:
                if "non" in part or "non-metal" in part:
                    pipe_material = "non_metal"
                else:
                    pipe_material = "metal"

        return original, canonical, pipe_material

    def _parse_filename(self, path: Path) -> tuple[str | None, str | None]:
        """Returns (site_id, session_id) from filename pattern {site}.{sensor}.{idx}.{time}."""
        m = _FILENAME_WAV_RE.match(path.stem)
        if m:
            site_id = m.group("site")
            # Group: same site + sensor index = same recording session
            session_id = f"hk_{site_id}_{m.group('sensor')}"
            return site_id, session_id
        return None, None
