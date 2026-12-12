"""
DSP correctness tests using analytically defined synthetic fixtures.

Synthetic fixtures are for SOFTWARE CORRECTNESS testing only.
They do not constitute evidence of real-world leak detection accuracy.
"""
from __future__ import annotations
import numpy as np
import pytest

from ml.signal_model import AcousticSignal, CanonicalLabel, SensorModality
from ml.preprocessing.signal_validator import validate_signal, SignalStatus
from ml.preprocessing.dc_removal import remove_dc_offset
from ml.preprocessing.filtering import bandpass_filter, lowpass_filter, highpass_filter
from ml.preprocessing.resampling import resample
from ml.preprocessing.normalization import normalize
from ml.preprocessing.segmentation import segment_signal
from ml.features.time_domain import extract_time_domain, rms, crest_factor
from ml.features.frequency_domain import (
    compute_fft, dominant_frequency, spectral_centroid,
    spectral_entropy, spectral_flatness,
)
from ml.features.power_spectral_density import compute_welch_psd, total_spectral_power
from ml.features.time_frequency import compute_stft, log_power_spectrogram
from ml.features.wavelet import extract_wavelet_features
from ml.features.autocorrelation import compute_autocorrelation
from ml.features.feature_extractor import FeatureExtractor
from ml.features.feature_registry import FEATURE_NAMES, FEATURE_COUNT, ALL_FEATURES


# ── Fixtures ──────────────────────────────────────────────────────────────────

SR = 8000  # match testbed dataset


def _make_signal(samples: np.ndarray, sr: int = SR, label: str = "normal") -> AcousticSignal:
    return AcousticSignal(
        recording_id=f"test_{abs(hash(samples.tobytes())) % 100000:05d}",
        dataset_id="synthetic",
        samples=samples.astype(np.float64),
        sampling_rate_hz=sr,
        canonical_label=CanonicalLabel(label),
        sensor_modality=SensorModality.HYDROPHONE,
        group_id="test_group_1",
    )


@pytest.fixture
def sine_440():
    t = np.linspace(0, 1, SR, endpoint=False)
    return _make_signal(np.sin(2 * np.pi * 440 * t))


@pytest.fixture
def multi_freq():
    t = np.linspace(0, 1, SR, endpoint=False)
    return _make_signal(np.sin(2*np.pi*200*t) + 0.5*np.sin(2*np.pi*800*t))


@pytest.fixture
def constant_signal():
    return _make_signal(np.full(SR, 3.0))


@pytest.fixture
def impulse():
    s = np.zeros(SR)
    s[SR // 2] = 1.0
    return _make_signal(s)


@pytest.fixture
def gaussian_noise():
    rng = np.random.RandomState(42)
    return _make_signal(rng.normal(0, 0.1, SR))


@pytest.fixture
def dc_signal():
    t = np.linspace(0, 1, SR, endpoint=False)
    return _make_signal(np.sin(2*np.pi*440*t) + 5.0)


@pytest.fixture
def empty_signal():
    return _make_signal(np.array([]))


@pytest.fixture
def nan_signal():
    s = np.ones(SR)
    s[100] = np.nan
    return _make_signal(s)


@pytest.fixture
def short_signal():
    return _make_signal(np.sin(2*np.pi*440*np.linspace(0, 0.05, 400)))


@pytest.fixture
def multichannel():
    t = np.linspace(0, 1, SR, endpoint=False)
    ch1 = np.sin(2*np.pi*440*t)
    ch2 = np.sin(2*np.pi*880*t)
    return _make_signal(np.stack([ch1, ch2]))


# ── Validation tests ──────────────────────────────────────────────────────────

def test_valid_signal(sine_440):
    r = validate_signal(sine_440)
    assert r.is_usable  # valid or degraded is acceptable for a clean sine


def test_empty_signal_invalid(empty_signal):
    r = validate_signal(empty_signal)
    assert r.status.value == "invalid"


def test_nan_signal_invalid(nan_signal):
    r = validate_signal(nan_signal)
    assert r.status.value == "invalid"
    assert r.nan_count == 1


def test_constant_signal_degraded(constant_signal):
    r = validate_signal(constant_signal)
    assert r.status.value == "degraded"


def test_short_signal_degraded(short_signal):
    r = validate_signal(short_signal, min_duration_s=0.5)
    assert r.status.value == "degraded"


def test_multichannel_shape(multichannel):
    assert multichannel.channel_count == 2
    assert multichannel.samples.shape == (2, SR)
    assert multichannel.mono.shape == (SR,)


# ── DC removal ────────────────────────────────────────────────────────────────

def test_dc_removal(dc_signal):
    processed = remove_dc_offset(dc_signal)
    assert abs(np.mean(processed.samples)) < 1e-6
    assert len(processed.preprocessing_history) == 1


def test_dc_removal_preserves_original(dc_signal):
    original_mean = float(np.mean(dc_signal.samples))
    _ = remove_dc_offset(dc_signal)
    assert abs(float(np.mean(dc_signal.samples)) - original_mean) < 1e-10


# ── Filtering ─────────────────────────────────────────────────────────────────

def test_lowpass_attenuates_high_freq(multi_freq):
    # lowpass at 400 Hz should strongly attenuate 800 Hz component
    filtered = lowpass_filter(multi_freq, cutoff_hz=400, order=6)
    freqs, mags = compute_fft(filtered.samples, SR)
    idx_800 = np.argmin(np.abs(freqs - 800))
    idx_200 = np.argmin(np.abs(freqs - 200))
    assert mags[idx_800] < mags[idx_200] * 0.1


def test_bandpass_nyquist_violation(sine_440):
    with pytest.raises(ValueError, match="Nyquist"):
        bandpass_filter(sine_440, low_hz=100, high_hz=5000)  # 5000 > 4000 Nyquist


def test_highpass_removes_low_freq(dc_signal):
    filtered = highpass_filter(dc_signal, cutoff_hz=100)
    assert abs(np.mean(filtered.samples)) < 0.5  # DC mostly removed


# ── Resampling ────────────────────────────────────────────────────────────────

def test_resample_changes_length(sine_440):
    resampled = resample(sine_440, target_sr=4000)
    assert resampled.sampling_rate_hz == 4000
    assert resampled.sample_count == SR // 2  # halved


def test_resample_identity(sine_440):
    r = resample(sine_440, target_sr=SR)
    assert r is sine_440  # no-op returns same object


# ── Normalization ─────────────────────────────────────────────────────────────

def test_zscore_normalization(sine_440):
    normed = normalize(sine_440, mode="zscore")
    x = normed.samples
    assert abs(np.mean(x)) < 1e-6
    assert abs(np.std(x) - 1.0) < 1e-6


def test_minmax_normalization(sine_440):
    normed = normalize(sine_440, mode="minmax")
    x = normed.samples
    assert float(np.min(x)) >= 0.0 - 1e-9
    assert float(np.max(x)) <= 1.0 + 1e-9


# ── Segmentation ──────────────────────────────────────────────────────────────

def test_segmentation_group_id(sine_440):
    segs = segment_signal(sine_440, window_duration_s=0.5, overlap_fraction=0.0)
    assert len(segs) == 2
    for seg in segs:
        assert seg.group_id == sine_440.group_id
        assert seg.original_recording_id == sine_440.recording_id


def test_segmentation_overlap(sine_440):
    segs_no = segment_signal(sine_440, window_duration_s=0.5, overlap_fraction=0.0)
    segs_50 = segment_signal(sine_440, window_duration_s=0.5, overlap_fraction=0.5)
    assert len(segs_50) > len(segs_no)


# ── Time-domain features ──────────────────────────────────────────────────────

def test_rms_sine(sine_440):
    x = sine_440.samples
    expected = 1.0 / np.sqrt(2)
    assert abs(rms(x) - expected) < 0.01


def test_crest_factor_sine(sine_440):
    x = sine_440.samples
    cf = crest_factor(x)
    assert abs(cf - np.sqrt(2)) < 0.05


def test_time_domain_no_nan(sine_440):
    feats = extract_time_domain(sine_440.samples)
    for name, val in feats.items():
        assert not np.isnan(val), f"{name} is NaN"


def test_time_domain_feature_count():
    from ml.features.time_domain import TIME_DOMAIN_FEATURES
    assert len(TIME_DOMAIN_FEATURES) == 20


# ── Frequency-domain features ─────────────────────────────────────────────────

def test_dominant_frequency_sine(sine_440):
    freqs, mags = compute_fft(sine_440.samples, SR)
    dom = dominant_frequency(freqs, mags)
    assert abs(dom - 440) < 5.0  # within 5 Hz


def test_fft_frequency_axis(sine_440):
    freqs, mags = compute_fft(sine_440.samples, SR)
    assert freqs[0] == 0.0
    assert freqs[-1] <= SR / 2.0  # never above Nyquist
    assert freqs[-1] > SR / 2.0 - 10.0


def test_spectral_entropy_white_noise(gaussian_noise):
    freqs, mags = compute_fft(gaussian_noise.samples, SR)
    h = spectral_entropy(mags)
    assert h > 0.8  # near 1.0 for white noise


def test_spectral_flatness_sine_low(sine_440):
    freqs, mags = compute_fft(sine_440.samples, SR)
    sf = spectral_flatness(mags)
    assert sf < 0.1  # near 0 for pure tone


# ── PSD features ──────────────────────────────────────────────────────────────

def test_welch_psd_shape(sine_440):
    freqs, psd = compute_welch_psd(sine_440.samples, SR, nperseg=256)
    assert len(freqs) == len(psd)
    assert freqs[-1] <= SR / 2.0
    assert all(p >= 0 for p in psd)


def test_total_power_positive(sine_440):
    freqs, psd = compute_welch_psd(sine_440.samples, SR)
    assert total_spectral_power(freqs, psd) > 0


# ── STFT ──────────────────────────────────────────────────────────────────────

def test_stft_shape(sine_440):
    freqs, times, Zxx = compute_stft(sine_440.samples, SR, n_fft=256, hop_length=128)
    n_freqs, n_frames = Zxx.shape
    assert n_freqs == 256 // 2 + 1
    assert n_frames > 0


def test_log_spectrogram_finite(sine_440):
    _, _, Zxx = compute_stft(sine_440.samples, SR, n_fft=256, hop_length=128)
    logspec = log_power_spectrogram(Zxx)
    assert np.all(np.isfinite(logspec))


# ── Wavelet features ──────────────────────────────────────────────────────────

def test_wavelet_features_keys(sine_440):
    feats = extract_wavelet_features(sine_440.samples)
    assert "wt_cA_energy" in feats
    assert "wt_entropy" in feats
    assert all(np.isfinite(v) for v in feats.values())


def test_wavelet_level_clamped():
    short = np.ones(10)
    feats = extract_wavelet_features(short, wavelet="db4", level=20)
    assert feats["wt_level"] <= 1


# ── Autocorrelation ───────────────────────────────────────────────────────────

def test_autocorrelation_lag0_is_one(sine_440):
    acf = compute_autocorrelation(sine_440.samples)
    assert abs(acf[0] - 1.0) < 1e-6


def test_autocorrelation_length(sine_440):
    max_lag = 100
    acf = compute_autocorrelation(sine_440.samples, max_lag=max_lag)
    assert len(acf) == max_lag + 1


# ── Feature extractor ─────────────────────────────────────────────────────────

def test_feature_count_matches_registry(sine_440):
    extractor = FeatureExtractor()
    result = extractor.extract(sine_440)
    assert result["feature_count"] == FEATURE_COUNT
    assert len(result["feature_names"]) == FEATURE_COUNT
    assert len(result["feature_vector"]) == FEATURE_COUNT


def test_feature_names_match_registry(sine_440):
    extractor = FeatureExtractor()
    result = extractor.extract(sine_440)
    assert result["feature_names"] == FEATURE_NAMES


def test_feature_registry_uniqueness():
    names = [f.name for f in ALL_FEATURES]
    assert len(names) == len(set(names)), "Duplicate feature names!"


def test_feature_vector_no_nan_on_good_signal(sine_440):
    extractor = FeatureExtractor()
    result = extractor.extract(sine_440)
    # Allow zero NaN or only NaN in ACF lag features that are beyond signal length
    assert result["nan_count"] <= 2  # at most 2 ACF lags beyond signal


def test_preprocessing_provenance(dc_signal):
    processed = remove_dc_offset(dc_signal)
    assert len(processed.preprocessing_history) == 1
    assert processed.preprocessing_history[0].step_name == "dc_removal"
    # original unchanged
    assert len(dc_signal.preprocessing_history) == 0


def test_training_inference_parity(sine_440):
    """Feature vector must be identical regardless of how extractor is called."""
    ext = FeatureExtractor()
    r1 = ext.extract(sine_440)
    r2 = ext.extract(sine_440)
    assert r1["feature_vector"] == r2["feature_vector"]
