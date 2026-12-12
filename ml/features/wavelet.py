"""
Discrete wavelet transform features using PyWavelets.

Decomposition depth is validated against signal length.
Features: coefficient energy, RMS, std, relative energy, wavelet entropy.
"""
from __future__ import annotations
import numpy as np
import pywt


def _max_level(n: int, wavelet: str) -> int:
    return pywt.dwt_max_level(n, pywt.Wavelet(wavelet))


def compute_dwt(
    x: np.ndarray,
    *,
    wavelet: str = "db4",
    level: int | None = None,
    mode: str = "periodization",
) -> list[np.ndarray]:
    """
    Compute DWT coefficients. Returns [cA_N, cD_N, ..., cD_1] (PyWavelets order).
    Level is clamped to the maximum valid depth for the signal length.
    """
    max_lv = _max_level(len(x), wavelet)
    if level is None:
        level = min(5, max_lv)
    else:
        level = min(level, max_lv)

    coeffs = pywt.wavedec(x, wavelet=wavelet, level=level, mode=mode)
    return coeffs


def _coeff_energy(c: np.ndarray) -> float:
    return float(np.sum(c ** 2))


def _coeff_rms(c: np.ndarray) -> float:
    if len(c) == 0:
        return 0.0
    return float(np.sqrt(np.mean(c ** 2)))


def _coeff_std(c: np.ndarray) -> float:
    return float(np.std(c))


def wavelet_entropy(energies: list[float]) -> float:
    """
    Wavelet entropy = -Σ p_j · log2(p_j)
    where p_j = E_j / Σ E_j
    """
    total = sum(energies)
    if total < 1e-20:
        return 0.0
    ps = [e / total for e in energies]
    return float(-sum(p * np.log2(p + 1e-12) for p in ps))


def extract_wavelet_features(
    x: np.ndarray,
    *,
    wavelet: str = "db4",
    level: int | None = None,
    mode: str = "periodization",
) -> dict[str, float]:
    """
    Extract wavelet features from a 1-D signal.

    Feature names:
      wt_cA_energy, wt_cA_rms, wt_cA_std
      wt_cD{k}_energy, wt_cD{k}_rms, wt_cD{k}_std  for k = level..1
      wt_cA_rel_energy, wt_cD{k}_rel_energy
      wt_entropy
    """
    coeffs = compute_dwt(x, wavelet=wavelet, level=level, mode=mode)
    energies = [_coeff_energy(c) for c in coeffs]
    total_energy = sum(energies)

    out: dict[str, float] = {}
    names = ["cA"] + [f"cD{len(coeffs) - 1 - i}" for i in range(len(coeffs) - 1)]

    for name, c, e in zip(names, coeffs, energies):
        out[f"wt_{name}_energy"] = e
        out[f"wt_{name}_rms"]    = _coeff_rms(c)
        out[f"wt_{name}_std"]    = _coeff_std(c)
        out[f"wt_{name}_rel_energy"] = (e / total_energy) if total_energy > 1e-20 else 0.0

    out["wt_entropy"] = wavelet_entropy(energies)
    out["wt_level"]   = float(len(coeffs) - 1)
    return out
