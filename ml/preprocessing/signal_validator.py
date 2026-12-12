"""
Signal validator for Digital Stethoscope 2.0.

Produces a structured QualityReport for every signal without modifying it.
Signals are classified as: VALID, DEGRADED, or INVALID.

Decision rules:
  INVALID  → empty, corrupt, NaN/Inf present, zero-length, wrong dimensionality
  DEGRADED → constant signal, clipped, excessive DC offset, short duration
  VALID    → passes all checks
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

import numpy as np

from ml.signal_model import AcousticSignal

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_MIN_DURATION_S        = 0.1    # < 100 ms → DEGRADED
_DC_OFFSET_THRESHOLD   = 0.1    # |mean| / rms > this → degraded DC
_CLIP_FRACTION_THRESH  = 0.005  # >0.5% samples at ±max → clipping suspected
_CONSTANT_STD_THRESH   = 1e-10  # std < this → constant signal


class SignalStatus(str, Enum):
    VALID    = "valid"
    DEGRADED = "degraded"
    INVALID  = "invalid"


@dataclass
class QualityIssue:
    code: str
    severity: str   # "critical" | "warning"
    description: str
    value: Optional[str] = None


@dataclass
class QualityReport:
    recording_id: str
    status: SignalStatus
    issues: list[QualityIssue] = field(default_factory=list)
    rms: Optional[float] = None
    peak: Optional[float] = None
    dc_offset: Optional[float] = None
    std: Optional[float] = None
    clip_fraction: Optional[float] = None
    nan_count: int = 0
    inf_count: int = 0

    @property
    def is_valid(self) -> bool:
        return self.status == SignalStatus.VALID

    @property
    def is_usable(self) -> bool:
        return self.status in (SignalStatus.VALID, SignalStatus.DEGRADED)


def validate_signal(
    signal: AcousticSignal,
    *,
    expected_channels: Optional[int] = None,
    min_duration_s: float = _MIN_DURATION_S,
    adc_full_scale: Optional[float] = None,
) -> QualityReport:
    """
    Validate an AcousticSignal and return a QualityReport.

    Parameters
    ----------
    signal : AcousticSignal
    expected_channels : int | None
        If provided, flag a mismatch.
    min_duration_s : float
        Minimum acceptable duration in seconds.
    adc_full_scale : float | None
        Known ADC full-scale value. If None, clipping is estimated from
        the signal's own max amplitude (heuristic only).
    """
    issues: list[QualityIssue] = []
    status = SignalStatus.VALID

    samples = signal.samples
    rid = signal.recording_id

    # ── 1. Empty signal ──────────────────────────────────────────────────────
    if samples.size == 0:
        issues.append(QualityIssue("empty_signal", "critical", "Signal contains zero samples."))
        return QualityReport(rid, SignalStatus.INVALID, issues)

    # ── 2. Dimensionality ────────────────────────────────────────────────────
    if samples.ndim not in (1, 2):
        issues.append(QualityIssue(
            "bad_dimensions", "critical",
            f"Expected 1-D or 2-D array, got {samples.ndim}-D."
        ))
        return QualityReport(rid, SignalStatus.INVALID, issues)

    # ── 3. NaN / Inf ─────────────────────────────────────────────────────────
    flat = samples.ravel()
    nan_count = int(np.sum(np.isnan(flat)))
    inf_count = int(np.sum(np.isinf(flat)))

    if nan_count > 0 or inf_count > 0:
        issues.append(QualityIssue(
            "nan_inf_values", "critical",
            f"Signal contains {nan_count} NaN and {inf_count} Inf values.",
            value=f"nan={nan_count},inf={inf_count}",
        ))
        return QualityReport(rid, SignalStatus.INVALID, issues,
                             nan_count=nan_count, inf_count=inf_count)

    # ── 4. Sampling rate ─────────────────────────────────────────────────────
    if signal.sampling_rate_hz <= 0:
        issues.append(QualityIssue(
            "invalid_sampling_rate", "critical",
            f"Sampling rate {signal.sampling_rate_hz} Hz is invalid."
        ))
        status = SignalStatus.INVALID

    # ── 5. Duration ──────────────────────────────────────────────────────────
    if signal.duration_seconds < min_duration_s:
        issues.append(QualityIssue(
            "too_short", "warning",
            f"Duration {signal.duration_seconds:.4f}s < minimum {min_duration_s}s.",
            value=str(signal.duration_seconds),
        ))
        if status == SignalStatus.VALID:
            status = SignalStatus.DEGRADED

    # ── 6. Channel count mismatch ─────────────────────────────────────────────
    if expected_channels is not None and signal.channel_count != expected_channels:
        issues.append(QualityIssue(
            "channel_mismatch", "warning",
            f"Expected {expected_channels} channels, got {signal.channel_count}.",
        ))
        if status == SignalStatus.VALID:
            status = SignalStatus.DEGRADED

    # ── 7. Finite statistics ──────────────────────────────────────────────────
    mono_flat = signal.mono if samples.ndim == 2 else flat
    std_val  = float(np.std(mono_flat))
    rms_val  = float(np.sqrt(np.mean(mono_flat ** 2)))
    peak_val = float(np.max(np.abs(mono_flat)))
    dc_val   = float(np.mean(mono_flat))

    # ── 8. Constant signal ────────────────────────────────────────────────────
    if std_val < _CONSTANT_STD_THRESH:
        issues.append(QualityIssue(
            "constant_signal", "warning",
            f"Signal is constant (std={std_val:.2e}).",
            value=str(std_val),
        ))
        if status == SignalStatus.VALID:
            status = SignalStatus.DEGRADED

    # ── 9. Clipping ───────────────────────────────────────────────────────────
    if adc_full_scale is not None:
        clip_level = adc_full_scale
    else:
        clip_level = peak_val  # heuristic: flag samples at the observed max

    clip_frac = 0.0
    if peak_val > 0 and clip_level > 0:
        clip_frac = float(np.mean(np.abs(mono_flat) >= clip_level * 0.9999))
    if clip_frac > _CLIP_FRACTION_THRESH:
        issues.append(QualityIssue(
            "clipping_suspected", "warning",
            f"{clip_frac*100:.2f}% of samples are at or near the peak amplitude.",
            value=f"{clip_frac:.6f}",
        ))
        if status == SignalStatus.VALID:
            status = SignalStatus.DEGRADED

    # ── 10. DC offset ─────────────────────────────────────────────────────────
    if rms_val > 0:
        dc_ratio = abs(dc_val) / rms_val
        if dc_ratio > _DC_OFFSET_THRESHOLD:
            issues.append(QualityIssue(
                "excessive_dc_offset", "warning",
                f"|DC| / RMS = {dc_ratio:.3f} exceeds threshold {_DC_OFFSET_THRESHOLD}.",
                value=f"{dc_val:.6f}",
            ))
            if status == SignalStatus.VALID:
                status = SignalStatus.DEGRADED

    return QualityReport(
        recording_id=rid,
        status=status,
        issues=issues,
        rms=round(rms_val, 8),
        peak=round(peak_val, 8),
        dc_offset=round(dc_val, 8),
        std=round(std_val, 8),
        clip_fraction=round(clip_frac, 8),
        nan_count=nan_count,
        inf_count=inf_count,
    )
