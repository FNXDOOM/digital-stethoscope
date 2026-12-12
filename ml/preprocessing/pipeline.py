"""
Configurable preprocessing pipeline.

A PreprocessingConfig drives the entire sequence: validation → DC removal
→ filtering → resampling → normalization. The same config must be used
for training and inference to prevent training-inference skew.
"""
from __future__ import annotations
import hashlib, json, logging
from dataclasses import asdict, dataclass, field
from typing import Optional
from ml.signal_model import AcousticSignal
from ml.preprocessing.signal_validator import validate_signal, QualityReport, SignalStatus
from ml.preprocessing.dc_removal import remove_dc_offset, detrend
from ml.preprocessing.filtering import bandpass_filter, highpass_filter, lowpass_filter
from ml.preprocessing.normalization import normalize, NormMode
from ml.preprocessing.resampling import resample

logger = logging.getLogger(__name__)


@dataclass
class PreprocessingConfig:
    # DC / detrend
    remove_dc: bool = True
    detrend_type: Optional[str] = None           # None | "linear" | "constant"

    # Filtering
    filter_type: Optional[str] = None            # None | "lowpass" | "highpass" | "bandpass"
    lowpass_hz: Optional[float] = None
    highpass_hz: Optional[float] = None
    bandpass_low_hz: Optional[float] = None
    bandpass_high_hz: Optional[float] = None
    filter_order: int = 4
    filter_mode: str = "offline"

    # Resampling
    target_sr_hz: Optional[int] = None

    # Normalization
    normalization_mode: NormMode = "none"

    # Validation
    skip_invalid: bool = False
    expected_channels: Optional[int] = None

    def config_hash(self) -> str:
        """Deterministic hash of this configuration for reproducibility."""
        d = {k: v for k, v in asdict(self).items() if v is not None}
        s = json.dumps(d, sort_keys=True, default=str)
        return hashlib.sha256(s.encode()).hexdigest()[:16]


def run_preprocessing(
    signal: AcousticSignal,
    config: PreprocessingConfig,
) -> tuple[AcousticSignal, QualityReport]:
    """
    Apply the full preprocessing pipeline to a signal.

    Returns
    -------
    (processed_signal, quality_report)
    If the signal is INVALID and skip_invalid is False, raises ValueError.
    """
    report = validate_signal(signal, expected_channels=config.expected_channels)

    if report.status == SignalStatus.INVALID:
        if not config.skip_invalid:
            raise ValueError(
                f"Signal {signal.recording_id} is INVALID: "
                + "; ".join(i.description for i in report.issues)
            )
        logger.warning("Skipping INVALID signal %s", signal.recording_id)
        return signal, report

    if report.status == SignalStatus.DEGRADED:
        logger.warning(
            "Signal %s is DEGRADED: %s",
            signal.recording_id,
            [i.description for i in report.issues],
        )

    s = signal

    if config.detrend_type is not None:
        s = detrend(s, type=config.detrend_type)
    elif config.remove_dc:
        s = remove_dc_offset(s)

    if config.filter_type == "lowpass" and config.lowpass_hz:
        s = lowpass_filter(s, cutoff_hz=config.lowpass_hz,
                           order=config.filter_order, mode=config.filter_mode)
    elif config.filter_type == "highpass" and config.highpass_hz:
        s = highpass_filter(s, cutoff_hz=config.highpass_hz,
                            order=config.filter_order, mode=config.filter_mode)
    elif config.filter_type == "bandpass" and config.bandpass_low_hz and config.bandpass_high_hz:
        s = bandpass_filter(s, low_hz=config.bandpass_low_hz,
                            high_hz=config.bandpass_high_hz,
                            order=config.filter_order, mode=config.filter_mode)

    if config.target_sr_hz and config.target_sr_hz != s.sampling_rate_hz:
        s = resample(s, target_sr=config.target_sr_hz)

    if config.normalization_mode != "none":
        s = normalize(s, mode=config.normalization_mode)

    return s, report
