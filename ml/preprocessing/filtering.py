"""
Digital filtering for acoustic signals.

All Butterworth filters use second-order sections (SOS) for numerical stability.
Offline (zero-phase) filtering uses sosfiltfilt.
Causal filtering uses sosfilt (for real-time / streaming inference).

Cutoff frequencies are validated against the Nyquist limit before use.
"""

from __future__ import annotations

import logging
from typing import Literal

import numpy as np
from scipy.signal import (
    butter,
    medfilt,
    sosfilt,
    sosfiltfilt,
)

from ml.signal_model import AcousticSignal, PreprocessingStep

logger = logging.getLogger(__name__)

FilterMode = Literal["offline", "causal"]


def _validate_cutoff(
    cutoff_hz: float | tuple[float, float],
    nyquist_hz: float,
    filter_type: str,
) -> None:
    """Raise ValueError if cutoff violates the Nyquist constraint."""
    if isinstance(cutoff_hz, (int, float)):
        freqs = [cutoff_hz]
    else:
        freqs = list(cutoff_hz)

    for f in freqs:
        if not (0 < f < nyquist_hz):
            raise ValueError(
                f"{filter_type} cutoff {f} Hz is outside the valid range "
                f"(0, {nyquist_hz}) Hz for sampling rate "
                f"{nyquist_hz * 2:.0f} Hz. "
                "Nyquist constraint violated."
            )


def lowpass_filter(
    signal: AcousticSignal,
    *,
    cutoff_hz: float,
    order: int = 4,
    mode: FilterMode = "offline",
) -> AcousticSignal:
    """
    Apply a Butterworth low-pass filter.

    Parameters
    ----------
    cutoff_hz : float   Cutoff frequency in Hz. Must be < Nyquist.
    order : int         Filter order (default 4).
    mode : str          "offline" (zero-phase) or "causal".
    """
    nyquist = signal.nyquist_hz
    _validate_cutoff(cutoff_hz, nyquist, "Low-pass")
    sos = butter(order, cutoff_hz / nyquist, btype="low", output="sos")
    new_samples = _apply_sos(sos, signal.samples, mode)
    step = PreprocessingStep(
        step_name="lowpass_filter",
        parameters={
            "cutoff_hz": cutoff_hz, "order": order, "mode": mode,
            "nyquist_hz": nyquist, "phase": "zero-phase" if mode == "offline" else "causal",
        },
        input_shape=tuple(signal.samples.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step)


def highpass_filter(
    signal: AcousticSignal,
    *,
    cutoff_hz: float,
    order: int = 4,
    mode: FilterMode = "offline",
) -> AcousticSignal:
    nyquist = signal.nyquist_hz
    _validate_cutoff(cutoff_hz, nyquist, "High-pass")
    sos = butter(order, cutoff_hz / nyquist, btype="high", output="sos")
    new_samples = _apply_sos(sos, signal.samples, mode)
    step = PreprocessingStep(
        step_name="highpass_filter",
        parameters={"cutoff_hz": cutoff_hz, "order": order, "mode": mode, "nyquist_hz": nyquist},
        input_shape=tuple(signal.samples.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step)


def bandpass_filter(
    signal: AcousticSignal,
    *,
    low_hz: float,
    high_hz: float,
    order: int = 4,
    mode: FilterMode = "offline",
) -> AcousticSignal:
    nyquist = signal.nyquist_hz
    if low_hz >= high_hz:
        raise ValueError(f"low_hz ({low_hz}) must be < high_hz ({high_hz}).")
    _validate_cutoff((low_hz, high_hz), nyquist, "Band-pass")
    sos = butter(order, [low_hz / nyquist, high_hz / nyquist], btype="band", output="sos")
    new_samples = _apply_sos(sos, signal.samples, mode)
    step = PreprocessingStep(
        step_name="bandpass_filter",
        parameters={"low_hz": low_hz, "high_hz": high_hz, "order": order, "mode": mode, "nyquist_hz": nyquist},
        input_shape=tuple(signal.samples.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step)


def notch_filter(
    signal: AcousticSignal,
    *,
    notch_hz: float,
    bandwidth_hz: float = 2.0,
    order: int = 2,
    mode: FilterMode = "offline",
) -> AcousticSignal:
    """
    Band-stop (notch) filter centred at notch_hz.
    Use only when a specific interference frequency is identified.
    """
    nyquist = signal.nyquist_hz
    low  = notch_hz - bandwidth_hz / 2
    high = notch_hz + bandwidth_hz / 2
    if low <= 0 or high >= nyquist:
        raise ValueError(
            f"Notch band [{low}, {high}] Hz is outside (0, {nyquist}) Hz."
        )
    sos = butter(order, [low / nyquist, high / nyquist], btype="bandstop", output="sos")
    new_samples = _apply_sos(sos, signal.samples, mode)
    step = PreprocessingStep(
        step_name="notch_filter",
        parameters={
            "notch_hz": notch_hz, "bandwidth_hz": bandwidth_hz,
            "order": order, "mode": mode, "nyquist_hz": nyquist,
        },
        input_shape=tuple(signal.samples.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step)


def median_filter(
    signal: AcousticSignal,
    *,
    kernel_size: int = 3,
) -> AcousticSignal:
    """
    Median filter — useful for removing impulsive noise.
    kernel_size must be odd.
    """
    if kernel_size % 2 == 0:
        raise ValueError(f"kernel_size must be odd, got {kernel_size}.")
    s = signal.samples
    if s.ndim == 1:
        new_samples = medfilt(s, kernel_size=kernel_size).astype(np.float64)
    else:
        new_samples = np.stack(
            [medfilt(ch, kernel_size=kernel_size).astype(np.float64) for ch in s]
        )
    step = PreprocessingStep(
        step_name="median_filter",
        parameters={"kernel_size": kernel_size},
        input_shape=tuple(s.shape),
        output_shape=tuple(new_samples.shape),
        notes="Non-linear filter. Does not have a frequency-domain transfer function.",
    )
    return signal.with_new_samples(new_samples, step)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _apply_sos(
    sos: np.ndarray,
    samples: np.ndarray,
    mode: FilterMode,
) -> np.ndarray:
    """Apply SOS filter to 1-D or 2-D (ch, n) samples array."""
    fn = sosfiltfilt if mode == "offline" else sosfilt

    if samples.ndim == 1:
        return fn(sos, samples).astype(np.float64)
    # multi-channel
    return np.stack(
        [fn(sos, ch).astype(np.float64) for ch in samples], axis=0
    )
