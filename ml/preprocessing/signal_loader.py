"""
Signal loader: reads WAV, FLAC, and RAW binary files into AcousticSignal.

RAW binary format for the experimental testbed dataset uses the
publisher-confirmed parameters:
  channels=1, samplerate=8000, subtype='PCM_32', endian='LITTLE'
These are NEVER guessed — they come from the publisher script.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf

from ml.signal_model import (
    AcousticSignal,
    CalibrationMetadata,
    CanonicalLabel,
    SensorModality,
)

logger = logging.getLogger(__name__)

# Publisher-confirmed RAW parameters for experimental testbed
_RAW_SAMPLERATE  = 8000
_RAW_CHANNELS    = 1
_RAW_SUBTYPE     = "PCM_32"
_RAW_ENDIAN      = "LITTLE"

SUPPORTED_EXTENSIONS = {".wav", ".flac", ".raw"}


def load_signal(
    path: Path,
    *,
    dataset_id: str,
    recording_id: Optional[str] = None,
    original_recording_id: Optional[str] = None,
    group_id: Optional[str] = None,
    recording_session_id: Optional[str] = None,
    sensor_modality: SensorModality = SensorModality.UNKNOWN,
    measurement_unit: Optional[str] = None,
    original_label: Optional[str] = None,
    canonical_label: CanonicalLabel = CanonicalLabel.UNKNOWN,
    calibration_metadata: Optional[CalibrationMetadata] = None,
    source_provenance: Optional[str] = None,
    # RAW override — use only when non-standard parameters are confirmed
    raw_samplerate: int = _RAW_SAMPLERATE,
    raw_channels: int = _RAW_CHANNELS,
    raw_subtype: str = _RAW_SUBTYPE,
    raw_endian: str = _RAW_ENDIAN,
    skip_sha256: bool = False,          # set True for large files on slow storage
) -> AcousticSignal:
    """
    Load an audio file and return an AcousticSignal.

    Parameters
    ----------
    path : Path
        Absolute path to the audio file.
    dataset_id : str
        Dataset the recording belongs to.
    recording_id : str | None
        If None, generated as dataset_id + SHA-256 prefix.

    Returns
    -------
    AcousticSignal
        Immutable signal with verified sampling rate and shape.

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    ValueError
        If the file format is unsupported or decoding fails.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Signal file not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension '{suffix}'. "
            f"Supported: {SUPPORTED_EXTENSIONS}"
        )

    # Compute SHA-256 for identity (skip for large files on slow storage)
    if skip_sha256:
        # Use filename + size as a fast surrogate ID
        file_size = path.stat().st_size
        sha256 = hashlib.sha256(f"{path.name}_{file_size}".encode()).hexdigest()
    else:
        sha256 = _sha256(path)
    if recording_id is None:
        recording_id = f"{dataset_id}_{sha256[:12]}"
    if original_recording_id is None:
        original_recording_id = path.stem

    # Decode
    if suffix == ".raw":
        samples, sr = _load_raw(path, raw_samplerate, raw_channels, raw_subtype, raw_endian)
        provenance_note = (
            f"RAW: sr={raw_samplerate}, ch={raw_channels}, "
            f"subtype={raw_subtype}, endian={raw_endian}"
        )
    else:
        try:
            samples, sr = sf.read(str(path), always_2d=False, dtype="float64")
        except Exception as exc:
            raise ValueError(f"Failed to decode {path}: {exc}") from exc
        provenance_note = f"soundfile decode from {suffix}"

    # Ensure float64 C-contiguous
    samples = np.ascontiguousarray(samples, dtype=np.float64)

    # Reshape: soundfile returns (n,) for mono or (n, ch) for multi.
    # We store as (n,) for mono or (ch, n) for multi.
    if samples.ndim == 2:
        samples = samples.T  # → (ch, n)

    full_provenance = (
        f"{source_provenance or ''} | {provenance_note} | sha256={sha256}"
    ).strip(" |")

    signal = AcousticSignal(
        recording_id=recording_id,
        dataset_id=dataset_id,
        original_recording_id=original_recording_id,
        group_id=group_id,
        recording_session_id=recording_session_id,
        sensor_modality=sensor_modality,
        measurement_unit=measurement_unit,
        samples=samples,
        sampling_rate_hz=int(sr),
        original_label=original_label,
        canonical_label=canonical_label,
        calibration_metadata=calibration_metadata,
        source_provenance=full_provenance,
    )

    logger.debug("Loaded %s", signal)
    return signal


def _load_raw(
    path: Path,
    samplerate: int,
    channels: int,
    subtype: str,
    endian: str,
) -> tuple[np.ndarray, int]:
    """Decode a RAW binary file using soundfile with explicit parameters."""
    try:
        data = sf.read(
            str(path),
            channels=channels,
            samplerate=samplerate,
            subtype=subtype,
            endian=endian,
            dtype="float64",
            always_2d=False,
        )
        return data[0], samplerate
    except Exception as exc:
        raise ValueError(
            f"Cannot decode RAW file {path} with "
            f"sr={samplerate}, ch={channels}, "
            f"subtype={subtype}, endian={endian}: {exc}"
        ) from exc


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()
