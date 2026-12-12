"""
Extract features from the 122 Experimental Testbed RAW recordings.
Captures topology (Branched/Looped) and sensor type as metadata.
Appends to results/dsp/testbed_features.csv.
"""
from __future__ import annotations

import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import numpy as np
import pandas as pd
from pathlib import Path

from ml.preprocessing.signal_loader import load_signal
from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
from ml.preprocessing.signal_validator import validate_signal, SignalStatus
from ml.features.feature_extractor import FeatureExtractor, FeatureConfig
from ml.features.feature_registry import FEATURE_NAMES
from ml.signal_model import CanonicalLabel, SensorModality

ROOT = Path("datasets/raw/experimental_testbed")
OUT = Path("results/dsp")

# Directory-label mapping (case-insensitive folder names)
FAULT_MAP = {
    "circumferential crack": ("CC", CanonicalLabel.LEAK),
    "gasket leak":           ("GL", CanonicalLabel.LEAK),
    "longitudinal crack":    ("LC", CanonicalLabel.LEAK),
    "orifice leak":          ("OL", CanonicalLabel.LEAK),
    "no-leak":               ("NL", CanonicalLabel.NORMAL),
    "background noise":      ("BN", CanonicalLabel.ENVIRONMENTAL_NOISE),
}
SENSOR_MAP = {
    "accelerometers": SensorModality.MEMS_ACCELEROMETER,
    "hydrophones":    SensorModality.HYDROPHONE,
    "dynamic_pressure": SensorModality.DYNAMIC_PRESSURE,
}

sources = []
for f in sorted(ROOT.rglob("*.raw")):
    rel = f.relative_to(ROOT)
    parts = [p.lower() for p in rel.parts]
    # Identify sensor, topology, fault from path
    sensor = next((SENSOR_MAP[k] for k in SENSOR_MAP if k in parts), None)
    topology = "branched" if "branched" in parts else "looped" if "looped" in parts else None
    fault_folder = None
    for p in rel.parts:
        if p.lower() in FAULT_MAP:
            fault_folder = p.lower()
    if sensor is None or fault_folder is None:
        continue
    code, label = FAULT_MAP[fault_folder]
    sources.append(dict(
        path=f, label=label, fault_code=code, sensor=sensor,
        topology=topology, fault_folder=fault_folder,
    ))

print(f"Testbed RAW files found: {len(sources)}")
by = {}
for s in sources:
    k = (s["sensor"].value, s["topology"], s["fault_code"])
    by[k] = by.get(k, 0) + 1
for k, v in sorted(by.items(), key=lambda x: (str(x[0][0]), str(x[0][1]), str(x[0][2]))):
    print(f"  {str(k[0]):20s} {str(k[1]):9s} {str(k[2]):3s}  x{v}")

prep = PreprocessingConfig(
    remove_dc=True, filter_type="highpass", highpass_hz=10,
    filter_order=4, normalization_mode="zscore", skip_invalid=True,
)
ext = FeatureExtractor(FeatureConfig())

rows, quarantined, failed = [], 0, 0
for idx, src in enumerate(sources):
    if idx % 10 == 0:
        print(f"  {idx}/{len(sources)}", flush=True)
    try:
        sig = load_signal(
            src["path"], dataset_id="experimental_testbed",
            sensor_modality=src["sensor"],
            canonical_label=src["label"],
            source_provenance=f"testbed:{src['topology']}:{src['fault_folder']}",
            group_id=f"tb_{src['fault_code']}_{src['path'].stem[:12]}",
            skip_sha256=True,
        )
        # Use the middle 10 s of each recording (documented windowed analysis;
        # full recordings average ~74 s; wavelet features on longer windows are
        # computationally prohibitive on this machine)
        mid = len(sig.samples) // 2
        half = min(10 * sig.sampling_rate_hz, len(sig.samples) // 2)
        from ml.signal_model import AcousticSignal
        sig = AcousticSignal(
            recording_id=sig.recording_id,
            dataset_id="experimental_testbed",
            sensor_modality=src["sensor"],
            canonical_label=src["label"],
            sampling_rate_hz=sig.sampling_rate_hz,
            samples=np.array(sig.samples[max(0, mid - half):mid + half], dtype=np.float64),
            source_provenance=f"testbed:{src['topology']}:{src['fault_folder']}",
            group_id=f"tb_{src['fault_code']}_{src['path'].stem[:12]}",
            measurement_unit=sig.measurement_unit,
        )
        proc, qr = run_preprocessing(sig, prep)
        if qr.status == SignalStatus.INVALID:
            quarantined += 1
            continue
        res = ext.extract(proc)
        row = dict(zip(res["feature_names"], res["feature_vector"]))
        row.update(
            recording_id=sig.recording_id,
            canonical_label=src["label"].value,
            dataset_id="experimental_testbed",
            sensor_modality=src["sensor"].value,
            topology=src["topology"],
            fault_code=src["fault_code"],
            sampling_rate_hz=sig.sampling_rate_hz,
            duration_s=round(len(sig.samples) / sig.sampling_rate_hz, 3),
            analysis_window_s=10.0,
            group_id=f"tb_{sig.recording_id}",
            nan_count=res["nan_count"],
        )
        rows.append(row)
    except Exception as e:
        failed += 1
        print(f"    FAIL {src['path'].name}: {e}")

df = pd.DataFrame(rows)
df.to_csv(OUT / "testbed_features.csv", index=False)
print(f"\nExtracted: {len(df)} | Quarantined: {quarantined} | Failed: {failed}")
if len(df):
    print("Labels:", df["canonical_label"].value_counts().to_dict())
    print("Sensors:", df["sensor_modality"].value_counts().to_dict())
    print("Topology:", df["topology"].value_counts().to_dict())
    print(f"Saved: {OUT}/testbed_features.csv")
