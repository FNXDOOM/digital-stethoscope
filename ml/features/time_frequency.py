"""
Short-Time Fourier Transform (STFT) and spectrogram computation.

Physical axes are preserved. Frequencies are computed from the actual
sampling rate. No bin above Nyquist is returned.
Logarithms use a numerical floor to prevent log(0).
"""
from __future__ import annotations
import numpy as np
from scipy.signal import stft as scipy_stft

LOG_FLOOR = 1e-10  # prevent log(0)


def compute_stft(
    x: np.ndarray,
    sampling_rate_hz: int,
    *,
    n_fft: int = 512,
    hop_length: int = 128,
    window: str = "hann",
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Compute the Short-Time Fourier Transform.

    Returns
    -------
    freqs : np.ndarray   shape (n_fft//2 + 1,)   Frequency axis in Hz.
    times : np.ndarray   shape (n_frames,)        Time axis in seconds.
    Zxx   : np.ndarray   shape (freqs, times)     Complex STFT matrix.
    """
    freqs, times, Zxx = scipy_stft(
        x,
        fs=sampling_rate_hz,
        window=window,
        nperseg=n_fft,
        noverlap=n_fft - hop_length,
        padded=False,
        boundary=None,
    )
    return freqs.astype(np.float64), times.astype(np.float64), Zxx.astype(np.complex128)


def magnitude_spectrogram(Zxx: np.ndarray) -> np.ndarray:
    return np.abs(Zxx).astype(np.float64)


def power_spectrogram(Zxx: np.ndarray) -> np.ndarray:
    return (np.abs(Zxx) ** 2).astype(np.float64)


def log_power_spectrogram(Zxx: np.ndarray, *, ref: float = 1.0) -> np.ndarray:
    """
    10 · log10(power / ref)   with a numerical floor.
    ref defaults to 1.0 (dimensionless). Set ref to the sensor's
    reference power when units are known.
    """
    pwr = power_spectrogram(Zxx)
    pwr_floored = np.where(pwr < LOG_FLOOR, LOG_FLOOR, pwr)
    return (10.0 * np.log10(pwr_floored / ref)).astype(np.float64)


def spectrogram_to_dict(
    freqs: np.ndarray,
    times: np.ndarray,
    spec: np.ndarray,
    kind: str = "log_power",
) -> dict:
    """
    Convert spectrogram arrays to a JSON-serializable dict for the API.
    Downsamples along the time axis for large spectrograms.
    """
    max_time_bins = 500
    if spec.shape[1] > max_time_bins:
        step = spec.shape[1] // max_time_bins
        spec = spec[:, ::step]
        times = times[::step]

    return {
        "kind": kind,
        "frequencies_hz": freqs.tolist(),
        "times_s": times.tolist(),
        "values": spec.tolist(),
        "shape": list(spec.shape),
    }
