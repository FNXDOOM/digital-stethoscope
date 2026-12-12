"""
Unified FeatureExtractor: extracts the full feature vector from an AcousticSignal.

CRITICAL: Training and inference MUST use the same instance / config to
prevent feature-ordering or parameter drift.

Output is a dict with:
  - feature_vector: list[float]  (same order as FEATURE_NAMES)
  - feature_names: list[str]
  - quality_flags: dict
  - processing_info: dict
"""
from __future__ import annotations
import hashlib, json, logging, time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from ml.signal_model import AcousticSignal, SignalSegment
from ml.features.time_domain import extract_time_domain
from ml.features.frequency_domain import extract_frequency_domain
from ml.features.power_spectral_density import extract_psd_features
from ml.features.band_energy import extract_band_energies, build_default_bands
from ml.features.wavelet import extract_wavelet_features
from ml.features.autocorrelation import extract_autocorrelation_features
from ml.features.feature_registry import FEATURE_NAMES, FEATURE_COUNT

logger = logging.getLogger(__name__)


@dataclass
class FeatureConfig:
    # FFT
    n_fft: Optional[int] = None
    fft_window: str = "hann"
    # PSD
    psd_nperseg: int = 256
    # Wavelet
    wavelet: str = "db4"
    wavelet_level: Optional[int] = None
    # ACF
    acf_lags_seconds: list = field(default_factory=lambda: [0.001, 0.005, 0.01, 0.05, 0.1])

    def config_hash(self) -> str:
        d = {k: v for k, v in self.__dict__.items()}
        s = json.dumps(d, sort_keys=True, default=str)
        return hashlib.sha256(s.encode()).hexdigest()[:16]


class FeatureExtractor:
    """
    Extracts features from an AcousticSignal or SignalSegment.

    Feature ordering is FIXED by FEATURE_NAMES from the registry.
    The same extractor instance must be used for training and inference.
    """

    def __init__(self, config: Optional[FeatureConfig] = None):
        self.config = config or FeatureConfig()

    def extract(
        self,
        signal: AcousticSignal | SignalSegment,
    ) -> dict:
        """
        Extract all features.

        Returns
        -------
        dict with keys:
          recording_id, feature_names, feature_vector,
          nan_count, processing_seconds, config_hash
        """
        t0 = time.perf_counter()
        cfg = self.config

        # Get mono signal
        if isinstance(signal, SignalSegment):
            x = signal.samples
            rid = signal.segment_id
            sr = signal.sampling_rate_hz
            label = signal.canonical_label.value
        else:
            x = signal.mono
            rid = signal.recording_id
            sr = signal.sampling_rate_hz
            label = signal.canonical_label.value

        x = np.asarray(x, dtype=np.float64)

        # Gather all features in canonical order
        raw: dict[str, float] = {}
        raw.update(extract_time_domain(x))
        raw.update(extract_frequency_domain(x, sr, n_fft=cfg.n_fft, window=cfg.fft_window))
        raw.update(extract_psd_features(x, sr, nperseg=cfg.psd_nperseg))
        bands = build_default_bands(sr / 2.0)
        raw.update(extract_band_energies(x, sr, bands, nperseg=cfg.psd_nperseg))
        raw.update(extract_wavelet_features(x, wavelet=cfg.wavelet, level=cfg.wavelet_level))
        raw.update(extract_autocorrelation_features(x, sr, lags_seconds=cfg.acf_lags_seconds))

        # Build vector in FIXED registry order
        vector = [float(raw.get(name, float("nan"))) for name in FEATURE_NAMES]
        nan_count = sum(1 for v in vector if np.isnan(v))

        elapsed = time.perf_counter() - t0
        logger.debug("Extracted %d features from %s in %.3fs", FEATURE_COUNT, rid, elapsed)

        return {
            "recording_id": rid,
            "canonical_label": label,
            "feature_names": FEATURE_NAMES,
            "feature_vector": vector,
            "feature_count": FEATURE_COUNT,
            "nan_count": nan_count,
            "processing_seconds": elapsed,
            "config_hash": cfg.config_hash(),
            "sampling_rate_hz": sr,
        }

    def extract_to_dataframe(
        self,
        signals: list[AcousticSignal | SignalSegment],
    ) -> pd.DataFrame:
        """Extract features from a list of signals and return a DataFrame."""
        rows = []
        for sig in signals:
            result = self.extract(sig)
            row = {name: val for name, val in zip(result["feature_names"], result["feature_vector"])}
            row["recording_id"] = result["recording_id"]
            row["canonical_label"] = result["canonical_label"]
            rows.append(row)

        df = pd.DataFrame(rows)
        # Ensure feature columns come first
        cols = ["recording_id", "canonical_label"] + FEATURE_NAMES
        return df[[c for c in cols if c in df.columns]]

    def save_features(
        self,
        df: pd.DataFrame,
        out_dir: str | Path,
        name: str = "features",
    ) -> None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_dir / f"{name}.csv", index=False)
        try:
            df.to_parquet(out_dir / f"{name}.parquet", index=False)
        except Exception as e:
            logger.warning("Could not write Parquet: %s", e)
