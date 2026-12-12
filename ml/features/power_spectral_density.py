"""
Welch PSD estimation and band-energy extraction.

Units: power per Hz (V²/Hz, Pa²/Hz, etc., depending on signal units).
Scaling follows scipy.signal.welch defaults ('density').
"""
from __future__ import annotations
import numpy as np
from scipy.signal import welch
from scipy.integrate import trapezoid


def compute_welch_psd(
    x: np.ndarray,
    sampling_rate_hz: int,
    *,
    nperseg: int = 256,
    noverlap: int | None = None,
    n_fft: int | None = None,
    window: str = "hann",
    detrend: str = "constant",
) -> tuple[np.ndarray, np.ndarray]:
    """
    Estimate PSD using Welch's method.

    Returns
    -------
    freqs : np.ndarray   Frequency axis (0 … Nyquist Hz).
    psd   : np.ndarray   Power spectral density (units²/Hz).
    """
    freqs, psd = welch(
        x,
        fs=sampling_rate_hz,
        window=window,
        nperseg=nperseg,
        noverlap=noverlap,
        nfft=n_fft,
        detrend=detrend,
        scaling="density",
    )
    return freqs.astype(np.float64), psd.astype(np.float64)


def total_spectral_power(freqs: np.ndarray, psd: np.ndarray) -> float:
    """Total power = ∫ PSD df (trapezoidal integration)."""
    return float(trapezoid(psd, freqs))


def band_power_absolute(
    freqs: np.ndarray,
    psd: np.ndarray,
    low_hz: float,
    high_hz: float,
) -> float:
    """Power in [low_hz, high_hz] via trapezoidal integration."""
    mask = (freqs >= low_hz) & (freqs <= high_hz)
    if mask.sum() < 2:
        return 0.0
    return float(trapezoid(psd[mask], freqs[mask]))


def band_power_relative(
    freqs: np.ndarray,
    psd: np.ndarray,
    low_hz: float,
    high_hz: float,
) -> float:
    """Band power normalised by total spectral power."""
    total = total_spectral_power(freqs, psd)
    if total < 1e-20:
        return 0.0
    return band_power_absolute(freqs, psd, low_hz, high_hz) / total


def extract_psd_features(
    x: np.ndarray,
    sampling_rate_hz: int,
    **welch_kwargs,
) -> dict[str, float]:
    freqs, psd = compute_welch_psd(x, sampling_rate_hz, **welch_kwargs)
    total = total_spectral_power(freqs, psd)
    peak_idx = int(np.argmax(psd))
    return {
        "psd_total_power":        total,
        "psd_peak_freq_hz":       float(freqs[peak_idx]),
        "psd_peak_value":         float(psd[peak_idx]),
        "psd_mean_value":         float(np.mean(psd)),
    }
