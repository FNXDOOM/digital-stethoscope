"""
Signal amplitude normalization.

Modes:
  zscore    : (x - mean) / std        — per-recording
  minmax    : (x - min) / (max - min) — per-recording
  robust    : (x - median) / IQR      — per-recording
  none      : identity transform

IMPORTANT: amplitude-removing normalization (z-score, min-max) must be
applied AFTER extracting calibration-sensitive amplitude features.
Dataset-level fitted scalers must be fit on training data only.
"""
from __future__ import annotations
from typing import Literal, Optional
import numpy as np
from ml.signal_model import AcousticSignal, PreprocessingStep

NormMode = Literal["zscore", "minmax", "robust", "none"]


def normalize(
    signal: AcousticSignal,
    *,
    mode: NormMode = "zscore",
    fitted_mean: Optional[float] = None,
    fitted_std: Optional[float] = None,
    fitted_min: Optional[float] = None,
    fitted_max: Optional[float] = None,
    fitted_median: Optional[float] = None,
    fitted_iqr: Optional[float] = None,
) -> AcousticSignal:
    """
    Normalize signal amplitude.

    If fitted_* parameters are supplied, those values are used instead
    of computing statistics from this signal (for inference-time use).
    """
    s = signal.samples
    flat = s.ravel()
    params: dict = {"mode": mode}

    if mode == "none":
        return signal

    if mode == "zscore":
        mean = fitted_mean if fitted_mean is not None else float(np.mean(flat))
        std  = fitted_std  if fitted_std  is not None else float(np.std(flat))
        if std < 1e-10:
            std = 1.0  # prevent division by zero; signal is constant
            params["std_fallback"] = "1.0 (constant signal)"
        new_samples = (s - mean) / std
        params.update({"mean": mean, "std": std})

    elif mode == "minmax":
        mn = fitted_min if fitted_min is not None else float(np.min(flat))
        mx = fitted_max if fitted_max is not None else float(np.max(flat))
        rng = mx - mn
        if rng < 1e-10:
            rng = 1.0
            params["range_fallback"] = "1.0 (constant signal)"
        new_samples = (s - mn) / rng
        params.update({"min": mn, "max": mx})

    elif mode == "robust":
        q1, q3 = np.percentile(flat, [25, 75])
        med = fitted_median if fitted_median is not None else float(np.median(flat))
        iqr = fitted_iqr   if fitted_iqr   is not None else float(q3 - q1)
        if iqr < 1e-10:
            iqr = 1.0
            params["iqr_fallback"] = "1.0"
        new_samples = (s - med) / iqr
        params.update({"median": med, "iqr": iqr})
    else:
        raise ValueError(f"Unknown normalization mode: {mode!r}")

    new_samples = new_samples.astype(np.float64)
    step = PreprocessingStep(
        step_name="normalize",
        parameters=params,
        input_shape=tuple(s.shape),
        output_shape=tuple(new_samples.shape),
        notes="Amplitude normalization removes calibrated amplitude information.",
    )
    return signal.with_new_samples(new_samples, step)
