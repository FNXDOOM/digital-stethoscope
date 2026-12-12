"""
DSP performance benchmark.

Measures median and p95 latency over repeated runs.
Reports: signal decode, preprocessing, FFT, spectrogram,
         feature extraction, total, batch throughput.
"""
from __future__ import annotations
import time, json, platform, sys, logging
from pathlib import Path
import numpy as np

logger = logging.getLogger(__name__)


def _time_fn(fn, *args, repeats=20, **kwargs):
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn(*args, **kwargs)
        times.append(time.perf_counter() - t0)
    return {
        "median_ms": round(float(np.median(times)) * 1000, 2),
        "p95_ms":    round(float(np.percentile(times, 95)) * 1000, 2),
        "min_ms":    round(float(np.min(times)) * 1000, 2),
        "max_ms":    round(float(np.max(times)) * 1000, 2),
        "repeats":   repeats,
    }


def run_benchmark(sr: int = 8000, duration_s: float = 1.0,
                  out_dir: str = "results/dsp") -> dict:
    from ml.signal_model import AcousticSignal, CanonicalLabel, SensorModality
    from ml.preprocessing.dc_removal import remove_dc_offset
    from ml.preprocessing.filtering import bandpass_filter
    from ml.features.frequency_domain import compute_fft
    from ml.features.time_frequency import compute_stft
    from ml.features.feature_extractor import FeatureExtractor

    rng = np.random.RandomState(0)
    n = int(sr * duration_s)
    samples = rng.normal(0, 0.1, n).astype(np.float64)

    signal = AcousticSignal(
        recording_id="benchmark_signal",
        dataset_id="benchmark",
        samples=samples,
        sampling_rate_hz=sr,
        canonical_label=CanonicalLabel.NORMAL,
        sensor_modality=SensorModality.HYDROPHONE,
    )

    extractor = FeatureExtractor()

    results = {
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "numpy": np.__version__,
            "signal_length_samples": n,
            "signal_duration_s": duration_s,
            "sampling_rate_hz": sr,
        },
        "benchmarks": {
            "dc_removal":          _time_fn(remove_dc_offset, signal),
            "bandpass_filter":     _time_fn(bandpass_filter, signal,
                                            low_hz=50, high_hz=3800, order=4),
            "fft":                 _time_fn(compute_fft, samples, sr),
            "stft":                _time_fn(compute_stft, samples, sr),
            "feature_extraction":  _time_fn(extractor.extract, signal),
        },
    }

    # Batch throughput
    batch = [signal] * 10
    t0 = time.perf_counter()
    for s in batch:
        extractor.extract(s)
    batch_elapsed = time.perf_counter() - t0
    results["benchmarks"]["batch_10_total_ms"] = round(batch_elapsed * 1000, 2)
    results["benchmarks"]["batch_throughput_signals_per_sec"] = round(10 / batch_elapsed, 1)

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    with open(out_path / "benchmark_results.json", "w") as f:
        json.dump(results, f, indent=2)

    logger.info("Benchmark complete. Results saved to %s", out_path)
    return results


if __name__ == "__main__":
    import logging as _l
    _l.basicConfig(level=_l.INFO)
    r = run_benchmark()
    print(json.dumps(r["benchmarks"], indent=2))
