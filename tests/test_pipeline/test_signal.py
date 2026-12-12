"""Tests for the signal processing interface."""
import numpy as np
import pytest
from pipeline.processing.signal import SignalProcessor


SR = 8000
T = np.linspace(0, 1, SR, endpoint=False)
SINE = np.sin(2 * np.pi * 440 * T)


class TestSignalProcessor:
    def test_remove_dc(self):
        dc_signal = SINE + 5.0
        out = SignalProcessor.remove_dc(dc_signal)
        assert abs(np.mean(out)) < 1e-10

    def test_bandpass_filter_passes_frequency(self):
        out = SignalProcessor.bandpass_filter(SINE, SR, 400, 500)
        assert np.max(np.abs(out)) > 0.1

    def test_bandpass_rejects_outside(self):
        out = SignalProcessor.bandpass_filter(SINE, SR, 1000, 2000)
        # 440 Hz is significantly attenuated by a 1000-2000 Hz bandpass
        assert np.max(np.abs(out)) < 0.1

    def test_bandpass_invalid_range_raises(self):
        with pytest.raises(ValueError):
            SignalProcessor.bandpass_filter(SINE, SR, 5000, 6000)  # above nyquist

    def test_resample_same_rate_identity(self):
        out = SignalProcessor.resample(SINE, SR, SR)
        np.testing.assert_array_equal(out, SINE)

    def test_resample_changes_length(self):
        out = SignalProcessor.resample(SINE, SR, SR // 2)
        assert len(out) == SR // 2

    def test_fft_frequency_resolution(self):
        result = SignalProcessor.compute_fft(SINE, SR)
        assert result.sampling_rate_hz == SR
        assert result.frequency_resolution_hz == pytest.approx(SR / SR, rel=1e-6)
        assert result.frequencies[0] == 0.0
        assert result.frequencies[-1] <= SR / 2

    def test_fft_peak_at_440hz(self):
        result = SignalProcessor.compute_fft(SINE, SR)
        peak_idx = np.argmax(result.magnitudes)
        peak_freq = result.frequencies[peak_idx]
        assert abs(peak_freq - 440) < 2.0  # within 2 Hz

    def test_welch_psd_shape(self):
        result = SignalProcessor.compute_welch_psd(SINE, SR, nperseg=256)
        assert len(result.frequencies) == len(result.psd)
        assert result.frequencies[-1] <= SR / 2

    def test_stft_shape(self):
        result = SignalProcessor.compute_stft(SINE, SR, n_fft=256, hop_length=128)
        assert result.magnitude.shape[0] > 0
        assert result.magnitude.shape[1] > 0

    def test_rms_nonzero(self):
        rms = SignalProcessor.compute_rms(SINE)
        assert rms == pytest.approx(1.0 / np.sqrt(2), rel=1e-3)

    def test_rms_history_shape(self):
        t, r = SignalProcessor.compute_rms_history(SINE, SR)
        assert len(t) == len(r)
        assert len(t) > 0

    def test_autocorrelation_peak_at_zero(self):
        ac = SignalProcessor.compute_autocorrelation(SINE)
        assert ac[0] == pytest.approx(1.0, abs=1e-6)

    def test_signal_quality_report(self):
        q = SignalProcessor.signal_quality(SINE, SR)
        assert q.sampling_rate_hz == SR
        assert q.nyquist_hz == SR / 2
        assert not q.is_constant
        assert not q.has_nan_inf
        assert q.rms > 0

    def test_quality_detects_nan(self):
        bad = SINE.copy()
        bad[100] = np.nan
        q = SignalProcessor.signal_quality(bad, SR)
        assert q.has_nan_inf
        assert q.nan_count == 1

    def test_quality_detects_clipping(self):
        clipped = np.ones(SR)
        q = SignalProcessor.signal_quality(clipped, SR)
        assert q.is_clipped
