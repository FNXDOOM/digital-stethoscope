"""
Anti-aliased polyphase resampling.

Rules:
- Never upsample a low-bandwidth signal and claim additional bandwidth.
- Record original and target sampling rates in the preprocessing history.
- Reject configurations that violate the Nyquist constraint.
"""
from __future__ import annotations
from math import gcd
import numpy as np
from scipy.signal import resample_poly
from ml.signal_model import AcousticSignal, PreprocessingStep


def resample(
    signal: AcousticSignal,
    *,
    target_sr: int,
) -> AcousticSignal:
    if target_sr <= 0:
        raise ValueError(f"target_sr must be positive, got {target_sr}.")
    if signal.sampling_rate_hz <= 0:
        raise ValueError("Cannot resample: source sampling_rate_hz is 0.")
    if target_sr == signal.sampling_rate_hz:
        return signal  # no-op

    orig_sr = signal.sampling_rate_hz
    g = gcd(orig_sr, target_sr)
    up = target_sr // g
    down = orig_sr // g

    s = signal.samples
    if s.ndim == 1:
        new_samples = resample_poly(s, up, down).astype(np.float64)
    else:
        new_samples = np.stack(
            [resample_poly(ch, up, down).astype(np.float64) for ch in s]
        )

    step = PreprocessingStep(
        step_name="resample",
        parameters={
            "original_sr_hz": orig_sr,
            "target_sr_hz": target_sr,
            "up": up, "down": down,
            "method": "polyphase_anti_aliased",
            "note": "Resampling does not create frequency content above original Nyquist.",
        },
        input_shape=tuple(s.shape),
        output_shape=tuple(new_samples.shape),
    )
    return signal.with_new_samples(new_samples, step, new_sampling_rate_hz=target_sr)
