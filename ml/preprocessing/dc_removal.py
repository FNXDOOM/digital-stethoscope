"""
DC offset removal and detrending.

DC removal: subtract the signal mean.
Detrending: remove a polynomial trend (constant or linear).
"""

from __future__ import annotations

import numpy as np
from scipy.signal import detrend as scipy_detrend

from ml.signal_model import AcousticSignal, PreprocessingStep


def remove_dc_offset(signal: AcousticSignal) -> AcousticSignal:
    """
    Subtract the channel mean from each channel.

    Mathematical definition:
        x_dc[n] = x[n] - mean(x)

    For multi-channel signals each channel is detrended independently.
    """
    s = signal.samples
    if s.ndim == 1:
        new_samples = s - np.mean(s)
    else:
        # (ch, n) → subtract per-channel mean
        new_samples = s - s.mean(axis=1, keepdims=True)

    step = PreprocessingStep(
        step_name="dc_removal",
        parameters={"method": "subtract_mean"},
        input_shape=tuple(s.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step)


def detrend(
    signal: AcousticSignal,
    *,
    type: str = "linear",   # "linear" | "constant"
) -> AcousticSignal:
    """
    Remove a polynomial trend from the signal.

    Parameters
    ----------
    type : str
        "constant" is equivalent to DC offset removal.
        "linear"  removes a least-squares linear trend.
    """
    if type not in ("linear", "constant"):
        raise ValueError(f"type must be 'linear' or 'constant', got {type!r}")

    s = signal.samples
    if s.ndim == 1:
        new_samples = scipy_detrend(s, type=type)
    else:
        new_samples = np.stack(
            [scipy_detrend(ch, type=type) for ch in s], axis=0
        )

    step = PreprocessingStep(
        step_name="detrend",
        parameters={"type": type},
        input_shape=tuple(s.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step)
