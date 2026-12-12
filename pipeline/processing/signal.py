"""
Reusable signal processing interface.

All methods operate on numpy arrays and return numpy arrays.
Sampling rate is always passed explicitly — never assumed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from scipy import signal as sp_signal
from scipy.signal import butter, sosfiltfilt


@dataclass
class SignalQualityReport:
    sampling_rate_hz: int
    sample_count: int
    duration_seconds: float
    nyquist_hz: float
    rms: float
    peak_amplitude: float
    dc_offset: float
    is_constant: bool
    is_clipped: bool
    clip_fraction: float
    has_nan_inf: bool
    nan_count: int
    inf_count: int
    snr_db: Optional[float] = None  # estimated if possible


@dataclass
class FFTResult:
    frequencies: np.ndarray
    magnitudes: np.ndarray  # linear amplitude spectrum
    power: np.ndarray        # power spectrum (magnitudes^2)
    sampling_rate_hz: int
    fft_size: int
    frequency_resolution_hz: float


@dataclass
class WelchPSDResult:
    frequencies: np.ndarray
    psd: np.ndarray
    sampling_rate_hz: int
    nperseg: int
    noverlap: int


@dataclass
class STFTResult:
    times: np.ndarray
    frequencies: np.ndarray
    Zxx: np.ndarray  # complex STFT matrix
    magnitude: np.ndarray  # |Zxx|
    sampling_rate_hz: int
    n_fft: int
    hop_length: int


class SignalProcessor:
    """
    Stateless signal processing operations.
    All methods are pure functions — no internal state.
    """

    # -------------------------------------------------------------------
    # Preprocessing
    # -------------------------------------------------------------------

    @staticmethod
    def remove_dc(signal: np.ndarray) -> np.ndarray:
        """Subtract the mean (DC offset removal)."""
        return signal - np.mean(signal)

    @staticmethod
    def bandpass_filter(
        signal: np.ndarray,
        sampling_rate_hz: int,
        low_hz: float,
        high_hz: float,
        order: int = 4,
    ) -> np.ndarray:
        """
        Zero-phase Butterworth bandpass filter.
        Frequencies must be within (0, nyquist).
        """
        nyquist = sampling_rate_hz / 2.0
        if not (0 < low_hz < nyquist and 0 < high_hz <= nyquist):
            raise ValueError(
                f"Filter frequencies must be in (0, {nyquist}] Hz. "
                f"Got low={low_hz}, high={high_hz}."
            )
        sos = butter(order, [low_hz / nyquist, high_hz / nyquist], btype="band", output="sos")
        return sosfiltfilt(sos, signal)

    @staticmethod
    def lowpass_filter(
        signal: np.ndarray,
        sampling_rate_hz: int,
        cutoff_hz: float,
        order: int = 4,
    ) -> np.ndarray:
        nyquist = sampling_rate_hz / 2.0
        if not (0 < cutoff_hz < nyquist):
            raise ValueError(f"Cutoff must be in (0, {nyquist}). Got {cutoff_hz}.")
        sos = butter(order, cutoff_hz / nyquist, btype="low", output="sos")
        return sosfiltfilt(sos, signal)

    @staticmethod
    def highpass_filter(
        signal: np.ndarray,
        sampling_rate_hz: int,
        cutoff_hz: float,
        order: int = 4,
    ) -> np.ndarray:
        nyquist = sampling_rate_hz / 2.0
        if not (0 < cutoff_hz < nyquist):
            raise ValueError(f"Cutoff must be in (0, {nyquist}). Got {cutoff_hz}.")
        sos = butter(order, cutoff_hz / nyquist, btype="high", output="sos")
        return sosfiltfilt(sos, signal)

    @staticmethod
    def resample(
        signal: np.ndarray,
        orig_sr: int,
        target_sr: int,
    ) -> np.ndarray:
        """
        Anti-aliased resampling using scipy.signal.resample_poly.
        Applies a low-pass filter before downsampling to prevent aliasing.
        """
        if orig_sr == target_sr:
            return signal
        from math import gcd
        g = gcd(orig_sr, target_sr)
        up = target_sr // g
        down = orig_sr // g
        return sp_signal.resample_poly(signal, up, down)

    @staticmethod
    def apply_window(signal: np.ndarray, window: str = "hann") -> np.ndarray:
        w = sp_signal.get_window(window, len(signal))
        return signal * w

    # -------------------------------------------------------------------
    # Spectral analysis
    # -------------------------------------------------------------------

    @staticmethod
    def compute_fft(
        signal: np.ndarray,
        sampling_rate_hz: int,
        n_fft: int | None = None,
    ) -> FFTResult:
        """
        Compute one-sided FFT magnitude spectrum.
        n_fft defaults to len(signal) (no zero-padding).
        """
        n = n_fft or len(signal)
        spectrum = np.fft.rfft(signal, n=n)
        magnitudes = np.abs(spectrum)
        power = magnitudes ** 2
        frequencies = np.fft.rfftfreq(n, d=1.0 / sampling_rate_hz)
        freq_res = sampling_rate_hz / n
        return FFTResult(
            frequencies=frequencies,
            magnitudes=magnitudes,
            power=power,
            sampling_rate_hz=sampling_rate_hz,
            fft_size=n,
            frequency_resolution_hz=round(freq_res, 6),
        )

    @staticmethod
    def compute_welch_psd(
        signal: np.ndarray,
        sampling_rate_hz: int,
        nperseg: int = 256,
        noverlap: int | None = None,
        window: str = "hann",
    ) -> WelchPSDResult:
        """Welch method power spectral density estimate."""
        noverlap = noverlap if noverlap is not None else nperseg // 2
        freqs, psd = sp_signal.welch(
            signal,
            fs=sampling_rate_hz,
            window=window,
            nperseg=nperseg,
            noverlap=noverlap,
        )
        return WelchPSDResult(
            frequencies=freqs,
            psd=psd,
            sampling_rate_hz=sampling_rate_hz,
            nperseg=nperseg,
            noverlap=noverlap,
        )

    @staticmethod
    def compute_stft(
        signal: np.ndarray,
        sampling_rate_hz: int,
        n_fft: int = 512,
        hop_length: int = 128,
        window: str = "hann",
    ) -> STFTResult:
        """Short-time Fourier transform."""
        freqs, times, Zxx = sp_signal.stft(
            signal,
            fs=sampling_rate_hz,
            window=window,
            nperseg=n_fft,
            noverlap=n_fft - hop_length,
        )
        return STFTResult(
            times=times,
            frequencies=freqs,
            Zxx=Zxx,
            magnitude=np.abs(Zxx),
            sampling_rate_hz=sampling_rate_hz,
            n_fft=n_fft,
            hop_length=hop_length,
        )

    # -------------------------------------------------------------------
    # Time-domain metrics
    # -------------------------------------------------------------------

    @staticmethod
    def compute_rms(signal: np.ndarray) -> float:
        """Root mean square amplitude."""
        return float(np.sqrt(np.mean(signal ** 2)))

    @staticmethod
    def compute_rms_history(
        signal: np.ndarray,
        sampling_rate_hz: int,
        frame_duration_s: float = 0.1,
        hop_duration_s: float = 0.05,
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Frame-by-frame RMS.
        Returns (time_centers_s, rms_values).
        """
        frame_len = int(frame_duration_s * sampling_rate_hz)
        hop_len = int(hop_duration_s * sampling_rate_hz)
        rms_vals = []
        centers = []
        for start in range(0, len(signal) - frame_len + 1, hop_len):
            frame = signal[start: start + frame_len]
            rms_vals.append(SignalProcessor.compute_rms(frame))
            centers.append((start + frame_len / 2) / sampling_rate_hz)
        return np.array(centers), np.array(rms_vals)

    @staticmethod
    def compute_autocorrelation(signal: np.ndarray, max_lag: int | None = None) -> np.ndarray:
        """Normalized autocorrelation."""
        n = len(signal)
        result = np.correlate(signal - signal.mean(), signal - signal.mean(), mode="full")
        result /= (result[n - 1] + 1e-12)
        if max_lag is not None:
            center = n - 1
            return result[center: center + max_lag + 1]
        return result[n - 1:]

    # -------------------------------------------------------------------
    # Signal quality
    # -------------------------------------------------------------------

    @staticmethod
    def signal_quality(
        signal: np.ndarray,
        sampling_rate_hz: int,
    ) -> SignalQualityReport:
        finite_mask = np.isfinite(signal)
        finite = signal[finite_mask]
        nan_count = int(np.sum(np.isnan(signal)))
        inf_count = int(np.sum(np.isinf(signal)))
        has_nan_inf = nan_count > 0 or inf_count > 0

        rms = SignalProcessor.compute_rms(finite) if len(finite) > 0 else 0.0
        peak = float(np.max(np.abs(finite))) if len(finite) > 0 else 0.0
        dc_offset = float(np.mean(finite)) if len(finite) > 0 else 0.0
        std = float(np.std(finite)) if len(finite) > 1 else 0.0
        is_constant = std < 1e-10

        clip_frac = 0.0
        is_clipped = False
        if peak > 0 and len(finite) > 0:
            clip_frac = float(np.mean(np.abs(finite) >= peak * 0.9999))
            is_clipped = clip_frac > 0.01

        return SignalQualityReport(
            sampling_rate_hz=sampling_rate_hz,
            sample_count=len(signal),
            duration_seconds=round(len(signal) / sampling_rate_hz, 6) if sampling_rate_hz > 0 else 0.0,
            nyquist_hz=sampling_rate_hz / 2.0,
            rms=round(rms, 8),
            peak_amplitude=round(peak, 8),
            dc_offset=round(dc_offset, 8),
            is_constant=is_constant,
            is_clipped=is_clipped,
            clip_fraction=round(clip_frac, 6),
            has_nan_inf=has_nan_inf,
            nan_count=nan_count,
            inf_count=inf_count,
        )
