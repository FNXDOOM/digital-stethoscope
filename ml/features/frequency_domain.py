"""
FFT-based frequency-domain features.

One-sided real FFT spectrum. Frequencies are computed from the actual
sampling rate. No frequency above the Nyquist limit is returned.

Windowing is applied before FFT; amplitude is corrected for the window.
FFT bin spacing: Δf = fs / N_fft   (physical frequency resolution)
"""
from __future__ import annotations
import numpy as np
from scipy.signal.windows import hann


def compute_fft(
    x: np.ndarray,
    sampling_rate_hz: int,
    *,
    n_fft: int | None = None,
    window: str = "hann",
) -> tuple[np.ndarray, np.ndarray]:
    """
    Compute the one-sided magnitude spectrum.

    Returns
    -------
    freqs : np.ndarray   Frequency axis in Hz (0 … Nyquist).
    mags  : np.ndarray   Amplitude spectrum (window-corrected, linear).
    """
    n = len(x)
    n_fft = n_fft or n

    if window == "hann":
        win = hann(n, sym=False).astype(np.float64)
        win_correction = float(np.sum(win))  # amplitude correction
    else:
        win = np.ones(n, dtype=np.float64)
        win_correction = float(n)

    xw = x * win
    spectrum = np.fft.rfft(xw, n=n_fft)
    mags = np.abs(spectrum) / win_correction  # amplitude spectrum

    # Double non-DC bins to recover one-sided energy
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sampling_rate_hz)
    return freqs.astype(np.float64), mags.astype(np.float64)


def _power(mags: np.ndarray) -> np.ndarray:
    return mags ** 2


def dominant_frequency(freqs: np.ndarray, mags: np.ndarray) -> float:
    """Frequency with the highest magnitude."""
    return float(freqs[np.argmax(mags)])


def spectral_centroid(freqs: np.ndarray, mags: np.ndarray) -> float:
    """f_c = Σ(f · |X(f)|) / Σ|X(f)|"""
    denom = float(np.sum(mags))
    if denom < 1e-10:
        return 0.0
    return float(np.sum(freqs * mags) / denom)


def spectral_bandwidth(freqs: np.ndarray, mags: np.ndarray) -> float:
    """BW = sqrt(Σ((f - f_c)² · |X(f)|) / Σ|X(f)|)"""
    fc = spectral_centroid(freqs, mags)
    denom = float(np.sum(mags))
    if denom < 1e-10:
        return 0.0
    return float(np.sqrt(np.sum(((freqs - fc) ** 2) * mags) / denom))


def spectral_rolloff(
    freqs: np.ndarray, mags: np.ndarray, *, threshold: float = 0.85
) -> float:
    """Frequency below which threshold fraction of total energy is contained."""
    pwr = _power(mags)
    total = np.sum(pwr)
    if total < 1e-10:
        return 0.0
    cumsum = np.cumsum(pwr)
    idx = np.searchsorted(cumsum, threshold * total)
    if idx >= len(freqs):
        idx = len(freqs) - 1
    return float(freqs[idx])


def spectral_flatness(mags: np.ndarray) -> float:
    """
    Wiener entropy = geometric mean / arithmetic mean of power spectrum.
    0 = pure tone, 1 = white noise.
    """
    pwr = _power(mags)
    pwr = np.where(pwr < 1e-10, 1e-10, pwr)
    gm = float(np.exp(np.mean(np.log(pwr))))
    am = float(np.mean(pwr))
    if am < 1e-10:
        return 0.0
    return gm / am


def spectral_entropy(mags: np.ndarray) -> float:
    """
    Normalised spectral entropy = -Σ p(f)·log2(p(f)) / log2(N).
    p(f) = |X(f)|² / Σ|X(f)|²
    """
    pwr = _power(mags)
    total = float(np.sum(pwr))
    if total < 1e-10:
        return 0.0
    p = pwr / total
    p = np.where(p < 1e-10, 1e-10, p)
    h = -float(np.sum(p * np.log2(p)))
    h_max = np.log2(len(p))
    return h / h_max if h_max > 0 else 0.0


def spectral_spread(freqs: np.ndarray, mags: np.ndarray) -> float:
    """Alias for spectral_bandwidth (second central spectral moment)."""
    return spectral_bandwidth(freqs, mags)


def spectral_skewness(freqs: np.ndarray, mags: np.ndarray) -> float:
    fc = spectral_centroid(freqs, mags)
    bw = spectral_bandwidth(freqs, mags)
    denom = float(np.sum(mags))
    if denom < 1e-10 or bw < 1e-10:
        return 0.0
    return float(np.sum(((freqs - fc) ** 3) * mags) / (denom * bw ** 3))


def spectral_kurtosis(freqs: np.ndarray, mags: np.ndarray) -> float:
    """Excess spectral kurtosis (fourth standardised spectral moment - 3)."""
    fc = spectral_centroid(freqs, mags)
    bw = spectral_bandwidth(freqs, mags)
    denom = float(np.sum(mags))
    if denom < 1e-10 or bw < 1e-10:
        return 0.0
    return float(np.sum(((freqs - fc) ** 4) * mags) / (denom * bw ** 4)) - 3.0


def spectral_peak_count(mags: np.ndarray, *, threshold_fraction: float = 0.1) -> int:
    """Number of local maxima above threshold_fraction * max(|X|)."""
    threshold = threshold_fraction * float(np.max(mags))
    peaks = 0
    for i in range(1, len(mags) - 1):
        if mags[i] > mags[i - 1] and mags[i] > mags[i + 1] and mags[i] > threshold:
            peaks += 1
    return peaks


FREQ_DOMAIN_FEATURES_META: dict[str, str] = {
    "fd_dominant_freq_hz":    "Frequency with maximum magnitude (Hz)",
    "fd_spectral_centroid_hz":"Weighted mean frequency (Hz)",
    "fd_spectral_bandwidth_hz":"Spectral bandwidth / spread (Hz)",
    "fd_spectral_rolloff_hz": "85% energy rolloff frequency (Hz)",
    "fd_spectral_flatness":   "Wiener spectral entropy ratio [0,1]",
    "fd_spectral_entropy":    "Normalised spectral entropy [0,1]",
    "fd_spectral_spread_hz":  "Second central spectral moment sqrt (Hz)",
    "fd_spectral_skewness":   "Third standardised spectral moment",
    "fd_spectral_kurtosis":   "Excess fourth standardised spectral moment",
    "fd_spectral_peak_count": "Number of local spectral peaks",
}


def extract_frequency_domain(
    x: np.ndarray,
    sampling_rate_hz: int,
    *,
    n_fft: int | None = None,
    window: str = "hann",
) -> dict[str, float]:
    freqs, mags = compute_fft(x, sampling_rate_hz, n_fft=n_fft, window=window)
    return {
        "fd_dominant_freq_hz":     dominant_frequency(freqs, mags),
        "fd_spectral_centroid_hz": spectral_centroid(freqs, mags),
        "fd_spectral_bandwidth_hz": spectral_bandwidth(freqs, mags),
        "fd_spectral_rolloff_hz":  spectral_rolloff(freqs, mags),
        "fd_spectral_flatness":    spectral_flatness(mags),
        "fd_spectral_entropy":     spectral_entropy(mags),
        "fd_spectral_spread_hz":   spectral_spread(freqs, mags),
        "fd_spectral_skewness":    spectral_skewness(freqs, mags),
        "fd_spectral_kurtosis":    spectral_kurtosis(freqs, mags),
        "fd_spectral_peak_count":  float(spectral_peak_count(mags)),
    }
