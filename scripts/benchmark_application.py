"""
Application performance benchmark — measures the RUNNING system.
Targets http://127.0.0.1:8001 (or :8000) and records median/p95 latencies.

Measurements (kept strictly separate):
  1. Computational DSP latency (feature extraction, in-process)
  2. Model inference latency (API)
  3. API response latency (health endpoint)
  4. Upload-to-result latency (full chain)
  5. DSP batch throughput (in-process)
"""
from __future__ import annotations

import io
import json
import platform
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, ".")

import numpy as np

API = "http://127.0.0.1:8001"
N_REPS = 20


def _pct(values, p):
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round(p / 100 * (len(s) - 1)))))
    return s[k]


def measure_api_latency(url, n=N_REPS):
    lat = []
    for _ in range(n):
        t0 = time.perf_counter()
        urllib.request.urlopen(url, timeout=10).read()
        lat.append((time.perf_counter() - t0) * 1000)
    return lat


def measure_inference(n=N_REPS):
    """POST a valid 78-vector, measure inference_ms from response + wall time."""
    rng = np.random.RandomState(7)
    vec = [round(float(v), 3) for v in rng.uniform(0.01, 0.9, 78)]
    body = json.dumps({"feature_vector": vec}).encode()
    lat, api_reported = [], []
    for _ in range(n):
        req = urllib.request.Request(
            f"{API}/api/v1/models/predict",
            data=body, headers={"Content-Type": "application/json"}, method="POST",
        )
        t0 = time.perf_counter()
        resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
        lat.append((time.perf_counter() - t0) * 1000)
        api_reported.append(resp["inference_ms"])
    return lat, api_reported


def measure_upload_to_result(n=10):
    """Upload a real WAV, then fetch features — wall-clock total."""
    wav = Path("test_upload.wav")
    if not wav.exists():
        return None, None
    lat = []
    for _ in range(n):
        boundary = "----ds2bench"
        data = wav.read_bytes()
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"bench.wav\"\r\nContent-Type: audio/wav\r\n\r\n"
        ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            f"{API}/api/v1/signals/upload",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        t0 = time.perf_counter()
        resp = json.loads(urllib.request.urlopen(req, timeout=60).read())
        rid = resp["recording_id"]
        # fetch features to complete the chain
        urllib.request.urlopen(f"{API}/api/v1/signals/{rid}/features", timeout=30).read()
        lat.append(time.perf_counter() - t0)
    return lat, None


def measure_dsp_in_process():
    """In-process DSP benchmark on synthetic 8 kHz, 1 s signals."""
    from ml.features.feature_extractor import FeatureExtractor, FeatureConfig
    from ml.signal_model import AcousticSignal, CanonicalLabel, SensorModality

    rng = np.random.RandomState(42)
    extractor = FeatureExtractor(FeatureConfig())
    lat = []
    for i in range(N_REPS):
        x = rng.normal(0, 0.1, 8000)
        sig = AcousticSignal(
            recording_id=f"bench_{i}",
            dataset_id="bench",
            sensor_modality=SensorModality.NOISE_LOGGER,
            canonical_label=CanonicalLabel.UNKNOWN,
            sampling_rate_hz=8000,
            samples=x,
        )
        t0 = time.perf_counter()
        extractor.extract(sig)
        lat.append((time.perf_counter() - t0) * 1000)
    # Throughput: signals/sec over 100 extractions
    signals = []
    for i in range(100):
        x = rng.normal(0, 0.1, 8000)
        signals.append(AcousticSignal(
            recording_id=f"thr_{i}", dataset_id="bench",
            sensor_modality=SensorModality.NOISE_LOGGER,
            canonical_label=CanonicalLabel.UNKNOWN,
            sampling_rate_hz=8000, samples=x,
        ))
    t0 = time.perf_counter()
    for s in signals:
        extractor.extract(s)
    total = time.perf_counter() - t0
    return lat, 100 / total


def main():
    print("=" * 60)
    print("DS2 Application Benchmark")
    print(f"Time: {datetime.now(timezone.utc).isoformat()}")
    print(f"Repetitions: {N_REPS}")
    print("=" * 60)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repetitions": N_REPS,
        "environment": {
            "cpu": platform.processor() or platform.machine(),
            "os": f"{platform.system()} {platform.release()}",
            "python": platform.python_version(),
            "machine": platform.machine(),
        },
        "latency_separation_note": (
            "Computational DSP/inference latency is measured separately from "
            "upload-to-result API latency. Neither is a physical sensor-to-alert "
            "latency; no physical devices exist."
        ),
    }

    # 1. API health latency
    try:
        api_lat = measure_api_latency(f"{API}/api/v1/system/health")
        report["api_health_latency_ms"] = {
            "median": round(statistics.median(api_lat), 2),
            "p95": round(_pct(api_lat, 95), 2),
        }
        print(f"API health: median={report['api_health_latency_ms']['median']}ms "
              f"p95={report['api_health_latency_ms']['p95']}ms")
    except Exception as e:
        print(f"API unreachable: {e}")
        report["api_health_latency_ms"] = {"error": str(e)}

    # 2. Inference latency
    try:
        inf_wall, inf_reported = measure_inference()
        report["inference_latency_ms"] = {
            "wall_median": round(statistics.median(inf_wall), 2),
            "wall_p95": round(_pct(inf_wall, 95), 2),
            "model_reported_median": round(statistics.median(inf_reported), 2),
        }
        print(f"Inference: wall median={report['inference_latency_ms']['wall_median']}ms "
              f"model={report['inference_latency_ms']['model_reported_median']}ms")
    except Exception as e:
        print(f"Inference failed: {e}")
        report["inference_latency_ms"] = {"error": str(e)}

    # 3. Upload-to-result
    try:
        u2r, _ = measure_upload_to_result(10)
        if u2r:
            report["upload_to_result_s"] = {
                "median": round(statistics.median(u2r), 3),
                "p95": round(_pct(u2r, 95), 3),
                "n": len(u2r),
            }
            print(f"Upload-to-result: median={report['upload_to_result_s']['median']}s")
    except Exception as e:
        print(f"Upload bench failed: {e}")
        report["upload_to_result_s"] = {"error": str(e)}

    # 4. In-process DSP
    try:
        dsp_lat, throughput = measure_dsp_in_process()
        report["dsp_feature_extraction_ms"] = {
            "median": round(statistics.median(dsp_lat), 2),
            "p95": round(_pct(dsp_lat, 95), 2),
        }
        report["dsp_throughput_signals_per_s"] = round(throughput, 1)
        print(f"DSP features: median={report['dsp_feature_extraction_ms']['median']}ms "
              f"throughput={report['dsp_throughput_signals_per_s']}/s")
    except Exception as e:
        print(f"DSP bench failed: {e}")
        report["dsp_feature_extraction_ms"] = {"error": str(e)}

    out = Path("research/publication_evidence/benchmark_results.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()
