"""
Training-only signal augmentation.

NEVER apply to validation or test sets in the primary evaluation.
Augmented signals are clearly tagged in their source_provenance.
"""
from __future__ import annotations
import numpy as np
from ml.signal_model import AcousticSignal, PreprocessingStep


def add_gaussian_noise(signal: AcousticSignal, *, snr_db: float = 20.0) -> AcousticSignal:
    s = signal.samples
    rms = float(np.sqrt(np.mean(s ** 2)))
    noise_rms = rms / (10 ** (snr_db / 20.0))
    noise = np.random.normal(0, noise_rms, s.shape).astype(np.float64)
    step = PreprocessingStep("augment_gaussian_noise",
        {"snr_db": snr_db, "noise_rms": noise_rms, "augmentation_only": True})
    result = signal.with_new_samples(s + noise, step)
    object.__setattr__(result, 'source_provenance',
        (signal.source_provenance or "") + "|aug:gaussian_noise")
    return result


def scale_amplitude(signal: AcousticSignal, *, scale: float) -> AcousticSignal:
    if scale <= 0:
        raise ValueError("scale must be positive.")
    step = PreprocessingStep("augment_amplitude_scale",
        {"scale": scale, "augmentation_only": True})
    result = signal.with_new_samples(signal.samples * scale, step)
    object.__setattr__(result, 'source_provenance',
        (signal.source_provenance or "") + f"|aug:scale_{scale:.2f}")
    return result


def time_shift(signal: AcousticSignal, *, shift_samples: int) -> AcousticSignal:
    s = signal.samples
    shifted = np.roll(s, shift_samples)
    step = PreprocessingStep("augment_time_shift",
        {"shift_samples": shift_samples, "augmentation_only": True})
    result = signal.with_new_samples(shifted, step)
    object.__setattr__(result, 'source_provenance',
        (signal.source_provenance or "") + f"|aug:shift_{shift_samples}")
    return result
