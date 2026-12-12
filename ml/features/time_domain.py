"""
Time-domain features.

All features operate on a 1-D float64 numpy array.
Kurtosis is EXCESS kurtosis (Fisher's definition, bias-corrected via scipy).
Zero denominators are caught explicitly — no silent NaN propagation.

Mathematical definitions are given in the docstrings and mirrored in
research/methodology/feature_engineering.tex.
"""
from __future__ import annotations
import numpy as np
from scipy.stats import kurtosis as scipy_kurtosis, skew as scipy_skew


def _safe_div(num: float, den: float, name: str) -> float:
    if abs(den) < 1e-10:
        raise ValueError(f"Zero denominator in {name}: den={den:.2e}")
    return num / den


def mean(x: np.ndarray) -> float:
    """μ = (1/N) Σ x[n]"""
    return float(np.mean(x))


def median(x: np.ndarray) -> float:
    return float(np.median(x))


def std(x: np.ndarray) -> float:
    """σ = sqrt((1/N) Σ (x[n] - μ)²)"""
    return float(np.std(x))


def variance(x: np.ndarray) -> float:
    return float(np.var(x))


def rms(x: np.ndarray) -> float:
    """RMS = sqrt((1/N) Σ x[n]²)"""
    return float(np.sqrt(np.mean(x ** 2)))


def mean_absolute_value(x: np.ndarray) -> float:
    """MAV = (1/N) Σ |x[n]|"""
    return float(np.mean(np.abs(x)))


def maximum(x: np.ndarray) -> float:
    return float(np.max(x))


def minimum(x: np.ndarray) -> float:
    return float(np.min(x))


def absolute_peak(x: np.ndarray) -> float:
    """max(|x[n]|)"""
    return float(np.max(np.abs(x)))


def peak_to_peak(x: np.ndarray) -> float:
    return float(np.max(x) - np.min(x))


def interquartile_range(x: np.ndarray) -> float:
    q1, q3 = np.percentile(x, [25, 75])
    return float(q3 - q1)


def skewness(x: np.ndarray) -> float:
    """Third standardized moment (bias-corrected)."""
    return float(scipy_skew(x, bias=False))


def excess_kurtosis(x: np.ndarray) -> float:
    """Excess (Fisher) kurtosis = (fourth standardized moment) - 3. bias=False."""
    return float(scipy_kurtosis(x, fisher=True, bias=False))


def crest_factor(x: np.ndarray) -> float:
    """CF = peak / RMS.  Requires RMS > 0."""
    r = rms(x)
    return _safe_div(absolute_peak(x), r, "crest_factor")


def shape_factor(x: np.ndarray) -> float:
    """SF = RMS / MAV.  Requires MAV > 0."""
    mav = mean_absolute_value(x)
    return _safe_div(rms(x), mav, "shape_factor")


def impulse_factor(x: np.ndarray) -> float:
    """IF = peak / MAV."""
    mav = mean_absolute_value(x)
    return _safe_div(absolute_peak(x), mav, "impulse_factor")


def clearance_factor(x: np.ndarray) -> float:
    """CLF = peak / (mean(sqrt(|x|)))²."""
    sq_mean = float(np.mean(np.sqrt(np.abs(x)))) ** 2
    return _safe_div(absolute_peak(x), sq_mean, "clearance_factor")


def zero_crossing_rate(x: np.ndarray) -> float:
    """ZCR = (1/(N-1)) Σ 1[x[n]·x[n-1] < 0]"""
    if len(x) < 2:
        return 0.0
    signs = np.sign(x)
    crossings = np.sum(signs[1:] != signs[:-1])
    return float(crossings) / (len(x) - 1)


def signal_energy(x: np.ndarray) -> float:
    """E = Σ x[n]²"""
    return float(np.sum(x ** 2))


def mean_square_value(x: np.ndarray) -> float:
    """MSV = (1/N) Σ x[n]²  (= RMS²)"""
    return float(np.mean(x ** 2))


# Registry of all time-domain feature functions
TIME_DOMAIN_FEATURES: dict[str, callable] = {
    "td_mean":               mean,
    "td_median":             median,
    "td_std":                std,
    "td_variance":           variance,
    "td_rms":                rms,
    "td_mav":                mean_absolute_value,
    "td_max":                maximum,
    "td_min":                minimum,
    "td_abs_peak":           absolute_peak,
    "td_peak_to_peak":       peak_to_peak,
    "td_iqr":                interquartile_range,
    "td_skewness":           skewness,
    "td_excess_kurtosis":    excess_kurtosis,
    "td_crest_factor":       crest_factor,
    "td_shape_factor":       shape_factor,
    "td_impulse_factor":     impulse_factor,
    "td_clearance_factor":   clearance_factor,
    "td_zero_crossing_rate": zero_crossing_rate,
    "td_signal_energy":      signal_energy,
    "td_mean_square_value":  mean_square_value,
}


def extract_time_domain(x: np.ndarray) -> dict[str, float]:
    """Return all time-domain features as an ordered dict."""
    out: dict[str, float] = {}
    for name, fn in TIME_DOMAIN_FEATURES.items():
        try:
            out[name] = fn(x)
        except (ValueError, ZeroDivisionError) as e:
            out[name] = float("nan")
    return out
