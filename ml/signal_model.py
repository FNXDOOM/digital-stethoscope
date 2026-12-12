"""
Canonical AcousticSignal representation for Digital Stethoscope 2.0.

Design principles:
- Original samples are NEVER modified in place. Every transformation
  returns a new AcousticSignal with an updated preprocessing_history.
- Multi-channel signals are preserved as-is; callers must explicitly
  request a mono mix or channel selection.
- Provenance is mandatory: every signal knows where it came from and
  what has been done to it.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

import numpy as np


class SensorModality(str, Enum):
    HYDROPHONE        = "hydrophone"
    NOISE_LOGGER      = "noise_logger"
    MEMS_ACCELEROMETER = "mems_accelerometer"
    DYNAMIC_PRESSURE  = "dynamic_pressure"
    PIEZOELECTRIC     = "piezoelectric"
    UNKNOWN           = "unknown"


class CanonicalLabel(str, Enum):
    LEAK               = "leak"
    NORMAL             = "normal"
    ENVIRONMENTAL_NOISE = "environmental_noise"
    UNKNOWN            = "unknown"


@dataclass
class CalibrationMetadata:
    """
    Sensor calibration metadata.

    sensitivity_db_re_1v_per_pa is relevant for hydrophones.
    Leave None for sensors where it has not been measured.
    Do NOT fabricate calibration values.
    """
    sensitivity_db_re_1v_per_pa: Optional[float] = None
    reference_pressure_pa: Optional[float] = None
    adc_full_scale_v: Optional[float] = None
    adc_resolution_bits: Optional[int] = None
    nominal_max_sps: Optional[int] = None   # e.g. 860 for ADS1115
    effective_sps: Optional[int] = None      # measured effective rate
    notes: Optional[str] = None


@dataclass
class PreprocessingStep:
    """Record of a single transformation applied to the signal."""
    step_name: str
    parameters: dict[str, Any]
    applied_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    input_shape: Optional[tuple[int, ...]] = None
    output_shape: Optional[tuple[int, ...]] = None
    notes: Optional[str] = None


@dataclass
class AcousticSignal:
    """
    Canonical representation of a single acoustic recording.

    Attributes
    ----------
    recording_id : str
        Globally unique identifier (dataset_id + SHA-256 prefix).
    dataset_id : str
        Source dataset identifier.
    original_recording_id : str | None
        Original filename stem or file identifier within the dataset.
    recording_session_id : str | None
        Session or experiment identifier for grouping purposes.
    group_id : str | None
        Leakage-safe grouping identifier. All segments from the same
        recording MUST share this value.
    sensor_modality : SensorModality
    measurement_unit : str | None
        Physical unit of the signal samples (e.g. "Pa", "m/s^2", "V").
        None when unknown — do not guess.
    samples : np.ndarray
        Signal array with shape (n_samples,) for mono or
        (n_channels, n_samples) for multi-channel.
        NEVER modify this array in place after construction.
    sampling_rate_hz : int
        Actual sampling rate from the file header or publisher-confirmed
        value. NEVER assume a default.
    channel_count : int
    sample_count : int
    duration_seconds : float
    original_label : str | None
        Raw label as found in the dataset (e.g. "NL", "leak_corner").
    canonical_label : CanonicalLabel
    calibration_metadata : CalibrationMetadata | None
    preprocessing_history : list[PreprocessingStep]
        Ordered list of transformations already applied.
        Empty for the original signal.
    source_provenance : str | None
        Human-readable origin (DOI, filename, adapter name).
    split_assignment : str | None
        "train", "validation", or "test". None until splitting is done.
    """

    # Identity
    recording_id: str
    dataset_id: str
    original_recording_id: Optional[str] = None
    recording_session_id: Optional[str] = None
    group_id: Optional[str] = None

    # Sensor
    sensor_modality: SensorModality = SensorModality.UNKNOWN
    measurement_unit: Optional[str] = None

    # Signal data
    samples: np.ndarray = field(default_factory=lambda: np.array([], dtype=np.float64))
    sampling_rate_hz: int = 0

    # Derived (auto-computed if not supplied)
    channel_count: int = 1
    sample_count: int = 0
    duration_seconds: float = 0.0

    # Labels
    original_label: Optional[str] = None
    canonical_label: CanonicalLabel = CanonicalLabel.UNKNOWN

    # Metadata
    calibration_metadata: Optional[CalibrationMetadata] = None
    preprocessing_history: list[PreprocessingStep] = field(default_factory=list)
    source_provenance: Optional[str] = None
    split_assignment: Optional[str] = None

    def __post_init__(self) -> None:
        # Make samples immutable-ish by setting writeable=False on the original
        if self.samples.size > 0:
            self.samples.flags.writeable = False

        # Auto-derive shape properties
        if self.samples.ndim == 1:
            self.channel_count = 1
            self.sample_count = len(self.samples)
        elif self.samples.ndim == 2:
            self.channel_count = self.samples.shape[0]
            self.sample_count = self.samples.shape[1]
        else:
            raise ValueError(
                f"samples must be 1-D or 2-D, got shape {self.samples.shape}"
            )

        if self.sampling_rate_hz > 0:
            self.duration_seconds = self.sample_count / self.sampling_rate_hz
        else:
            self.duration_seconds = 0.0

    @property
    def nyquist_hz(self) -> float:
        """Nyquist frequency for this signal's sampling rate."""
        return self.sampling_rate_hz / 2.0

    @property
    def mono(self) -> np.ndarray:
        """
        Return a single-channel view.
        For mono signals, returns the array unchanged.
        For multi-channel signals, returns the mean across channels.
        Call this explicitly — it is never done automatically.
        """
        if self.samples.ndim == 1:
            return self.samples
        return self.samples.mean(axis=0)

    def with_new_samples(
        self,
        new_samples: np.ndarray,
        step: PreprocessingStep,
        new_sampling_rate_hz: Optional[int] = None,
    ) -> "AcousticSignal":
        """
        Return a new AcousticSignal with updated samples and an appended
        preprocessing step. The original signal is not modified.
        """
        new_signal = deepcopy(self)
        new_signal.samples = new_samples.astype(np.float64)
        new_signal.samples.flags.writeable = False
        new_signal.preprocessing_history = list(self.preprocessing_history) + [step]
        if new_sampling_rate_hz is not None:
            new_signal.sampling_rate_hz = new_sampling_rate_hz
        new_signal.__post_init__()
        return new_signal

    def __repr__(self) -> str:
        return (
            f"AcousticSignal("
            f"id={self.recording_id!r}, "
            f"sr={self.sampling_rate_hz}Hz, "
            f"ch={self.channel_count}, "
            f"samples={self.sample_count}, "
            f"dur={self.duration_seconds:.3f}s, "
            f"label={self.canonical_label.value!r})"
        )


# ---------------------------------------------------------------------------
# Segment model
# ---------------------------------------------------------------------------

@dataclass
class SignalSegment:
    """
    A windowed excerpt from an AcousticSignal.

    All segments from the same recording share the same group_id and
    recording_session_id. This guarantees leakage-safe dataset splitting.
    """
    segment_id: str
    original_recording_id: str
    recording_session_id: Optional[str]
    group_id: Optional[str]
    samples: np.ndarray
    sampling_rate_hz: int
    start_sample: int
    end_sample: int
    start_time_seconds: float
    end_time_seconds: float
    window_function: str             # "rectangular", "hann", "hamming"
    canonical_label: CanonicalLabel
    split_assignment: Optional[str] = None
    source_provenance: Optional[str] = None

    def __post_init__(self) -> None:
        self.samples.flags.writeable = False

    @property
    def duration_seconds(self) -> float:
        return self.end_time_seconds - self.start_time_seconds

    @property
    def sample_count(self) -> int:
        return len(self.samples)
