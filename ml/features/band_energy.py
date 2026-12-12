"""
Frequency sub-band energy features.

Band boundaries are validated against the actual usable frequency range.
Both absolute and relative band energies are computed.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from ml.features.power_spectral_density import (
    compute_welch_psd, band_power_absolute, band_power_relative,
)


@dataclass
class FrequencyBand:
    name: str
    low_hz: float
    high_hz: float


def _validate_band(band: FrequencyBand, nyquist_hz: float) -> None:
    if band.low_hz < 0 or band.high_hz > nyquist_hz:
        raise ValueError(
            f"Band '{band.name}' [{band.low_hz}, {band.high_hz}] Hz "
            f"is outside usable range [0, {nyquist_hz}] Hz."
        )
    if band.low_hz >= band.high_hz:
        raise ValueError(
            f"Band '{band.name}': low_hz >= high_hz ({band.low_hz} >= {band.high_hz})."
        )


def build_default_bands(nyquist_hz: float) -> list[FrequencyBand]:
    """
    Sensor-agnostic default bands derived from the actual Nyquist frequency.
    Bands are relative to Nyquist to remain valid across different sampling rates.
    """
    n = nyquist_hz
    # Four equal-width relative bands
    step = n / 4
    return [
        FrequencyBand("band_0_25pct",   0.0,        step),
        FrequencyBand("band_25_50pct",  step,       2 * step),
        FrequencyBand("band_50_75pct",  2 * step,   3 * step),
        FrequencyBand("band_75_100pct", 3 * step,   n - 1.0),
    ]


def extract_band_energies(
    x: np.ndarray,
    sampling_rate_hz: int,
    bands: list[FrequencyBand] | None = None,
    *,
    nperseg: int = 256,
) -> dict[str, float]:
    """
    Extract absolute and relative band energies for each band.

    Returns feature names like:
      be_{band.name}_abs,  be_{band.name}_rel
    """
    nyquist = sampling_rate_hz / 2.0
    if bands is None:
        bands = build_default_bands(nyquist)

    for band in bands:
        _validate_band(band, nyquist)

    freqs, psd = compute_welch_psd(x, sampling_rate_hz, nperseg=nperseg)
    out: dict[str, float] = {}
    for band in bands:
        abs_e = band_power_absolute(freqs, psd, band.low_hz, band.high_hz)
        rel_e = band_power_relative(freqs, psd, band.low_hz, band.high_hz)
        out[f"be_{band.name}_abs"] = abs_e
        out[f"be_{band.name}_rel"] = rel_e
    return out
