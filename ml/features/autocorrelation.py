"""
Autocorrelation features.

Autocorrelation is normalised so that ACF(0) = 1.
Lags are expressed in both samples and seconds.
"""
from __future__ import annotations
import numpy as np


def compute_autocorrelation(x: np.ndarray, max_lag: int | None = None) -> np.ndarray:
    """
    Normalised autocorrelation function.

    R[k] = Σ_{n} x[n] · x[n+k] / Σ_{n} x[n]²

    Returns one-sided ACF from lag 0 to max_lag.
    """
    n = len(x)
    if max_lag is None:
        max_lag = n - 1
    max_lag = min(max_lag, n - 1)

    xc = x - np.mean(x)  # remove mean for unbiased ACF
    full = np.correlate(xc, xc, mode="full")
    mid = len(full) // 2
    acf = full[mid: mid + max_lag + 1]
    denom = full[mid]
    if abs(denom) < 1e-10:
        return np.zeros(max_lag + 1, dtype=np.float64)
    return (acf / denom).astype(np.float64)


def first_nonzero_peak_lag(acf: np.ndarray) -> int:
    """Index of the first local maximum after lag 0."""
    for i in range(1, len(acf) - 1):
        if acf[i] > acf[i - 1] and acf[i] > acf[i + 1]:
            return i
    return -1  # no peak found


def extract_autocorrelation_features(
    x: np.ndarray,
    sampling_rate_hz: int,
    *,
    lags_seconds: list[float] | None = None,
    max_lag_fraction: float = 0.5,
) -> dict[str, float]:
    """
    Extract ACF-based features.

    Parameters
    ----------
    lags_seconds : list[float] | None
        Specific lag times in seconds. If None, uses [0.001, 0.005, 0.01, 0.05, 0.1].
    max_lag_fraction : float
        Maximum lag as fraction of signal length.
    """
    if lags_seconds is None:
        lags_seconds = [0.001, 0.005, 0.01, 0.05, 0.1]

    max_lag = int(len(x) * max_lag_fraction)
    acf = compute_autocorrelation(x, max_lag=max_lag)

    out: dict[str, float] = {
        "acf_lag0": float(acf[0]),  # always 1.0
    }

    for lag_s in lags_seconds:
        lag_samples = int(round(lag_s * sampling_rate_hz))
        key = f"acf_lag_{int(lag_s * 1000):04d}ms"
        if lag_samples < len(acf):
            out[key] = float(acf[lag_samples])
        else:
            out[key] = float("nan")

    peak_lag = first_nonzero_peak_lag(acf)
    out["acf_first_peak_lag_samples"] = float(peak_lag)
    out["acf_first_peak_lag_seconds"] = float(peak_lag / sampling_rate_hz) if peak_lag > 0 else -1.0
    out["acf_first_peak_value"]       = float(acf[peak_lag]) if peak_lag > 0 else 0.0
    out["acf_decay_rate"]             = _decay_rate(acf, sampling_rate_hz)
    return out


def _decay_rate(acf: np.ndarray, sr: int) -> float:
    """
    Estimate the autocorrelation decay rate by fitting an exponential
    to the ACF envelope from lag 1 onwards.
    Returns the negative exponent (larger = faster decay).
    """
    if len(acf) < 4:
        return 0.0
    lags = np.arange(1, len(acf), dtype=np.float64) / sr
    vals = np.abs(acf[1:])
    vals = np.where(vals < 1e-10, 1e-10, vals)
    log_vals = np.log(vals)
    # Least-squares fit: log(|R[k]|) ≈ a·lag + b
    if len(lags) < 2:
        return 0.0
    slope = float(np.polyfit(lags, log_vals, 1)[0])
    return -slope  # positive for decaying ACF
