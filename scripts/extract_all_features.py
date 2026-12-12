"""
Extract features from ALL available recordings.
No per-label cap. Suppresses all warnings.
Saves results/dsp/all_features.csv
"""
import sys, os, logging, warnings
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import numpy as np
import pandas as pd
from pathlib import Path
from ml.preprocessing.signal_loader import load_signal
from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
from ml.features.feature_extractor import FeatureExtractor, FeatureConfig
from ml.features.feature_registry import FEATURE_NAMES
from ml.signal_model import CanonicalLabel, SensorModality
from ml.preprocessing.signal_validator import SignalStatus

DATASETS_RAW = Path("datasets/raw")
OUT = Path("results/dsp"); OUT.mkdir(parents=True, exist_ok=True)

# ── All source files ──────────────────────────────────────────
SOURCES = []

# Dongguan — all WAVs
for sub, label in [("dongguan/leak", CanonicalLabel.LEAK),
                   ("dongguan/no_leak", CanonicalLabel.NORMAL),
                   ("dongguan/environmental_noise", CanonicalLabel.ENVIRONMENTAL_NOISE)]:
    d = DATASETS_RAW / sub
    if d.exists():
        for f in sorted(d.glob("**/*.wav")):
            SOURCES.append(dict(path=f, label=label, sensor=SensorModality.NOISE_LOGGER,
                                dataset_id="dongguan", gp="dong"))

# Hong Kong hydrophones
for sub, label in [("hong_kong/hydrophones/Leak",    CanonicalLabel.LEAK),
                   ("hong_kong/hydrophones/No-Leak",  CanonicalLabel.NORMAL)]:
    d = DATASETS_RAW / sub
    if d.exists():
        for f in sorted(d.glob("**/*.wav")):
            SOURCES.append(dict(path=f, label=label, sensor=SensorModality.HYDROPHONE,
                                dataset_id="hong_kong", gp="hk_h"))

# Hong Kong noise loggers
for sub, label in [("hong_kong/noise_loggers/Leak-Metal",      CanonicalLabel.LEAK),
                   ("hong_kong/noise_loggers/Leak-NonMetal",    CanonicalLabel.LEAK),
                   ("hong_kong/noise_loggers/NoLeak-Metal",     CanonicalLabel.NORMAL),
                   ("hong_kong/noise_loggers/NoLeak-NonMetal",  CanonicalLabel.NORMAL)]:
    d = DATASETS_RAW / sub
    if d.exists():
        for f in sorted(d.glob("**/*.wav")):
            SOURCES.append(dict(path=f, label=label, sensor=SensorModality.NOISE_LOGGER,
                                dataset_id="hong_kong", gp="hk_nl"))

# Experimental testbed RAW files
TB_LABEL_MAP = {
    "circumferential crack": CanonicalLabel.LEAK,
    "gasket leak":           CanonicalLabel.LEAK,
    "longitudinal crack":    CanonicalLabel.LEAK,
    "orifice leak":          CanonicalLabel.LEAK,
    "no-leak":               CanonicalLabel.NORMAL,
    "background noise":      CanonicalLabel.ENVIRONMENTAL_NOISE,
}
for modality_dir, sensor in [
    ("experimental_testbed/hydrophones",    SensorModality.HYDROPHONE),
    ("experimental_testbed/accelerometers", SensorModality.MEMS_ACCELEROMETER),
]:
    d = DATASETS_RAW / modality_dir
    if d.exists():
        for f in sorted(d.glob("**/*.raw")):
            lbl = TB_LABEL_MAP.get(f.parent.name.lower().strip(), CanonicalLabel.UNKNOWN)
            if lbl == CanonicalLabel.UNKNOWN:
                continue
            SOURCES.append(dict(path=f, label=lbl, sensor=sensor,
                                dataset_id="experimental_testbed", gp="tb"))

print(f"Total source files: {len(SOURCES)}")
by_ds = {}
for s in SOURCES:
    k = (s["dataset_id"], s["label"].value)
    by_ds[k] = by_ds.get(k, 0) + 1
for k, v in sorted(by_ds.items()):
    print(f"  {k[0]:26s} {k[1]:22s} {v:4d}")

# ── Preprocessing config ──────────────────────────────────────
prep = PreprocessingConfig(
    remove_dc=True, filter_type="highpass", highpass_hz=10,
    filter_order=4, filter_mode="offline",
    normalization_mode="zscore", skip_invalid=True,
)
ext = FeatureExtractor(FeatureConfig())

rows, audit, failed, quarantined = [], [], 0, 0
total = len(SOURCES)

for idx, src in enumerate(SOURCES):
    if idx % 100 == 0:
        print(f"  Progress: {idx}/{total} ({100*idx//total}%)", flush=True)
    try:
        sig = load_signal(
            src["path"], dataset_id=src["dataset_id"],
            sensor_modality=src["sensor"],
            canonical_label=src["label"],
            source_provenance=f"{src['dataset_id']}:{src['path'].parent.name}",
            group_id=f"{src['gp']}_{src['path'].stem[:8]}",
            skip_sha256=(src["path"].suffix.lower() == ".raw"),
        )
        proc, qr = run_preprocessing(sig, prep)
        if qr.status == SignalStatus.INVALID:
            quarantined += 1
            audit.append(dict(recording_id=sig.recording_id, dataset_id=src["dataset_id"],
                               label=src["label"].value, status="quarantined",
                               reason="; ".join(i.description for i in qr.issues),
                               sr=sig.sampling_rate_hz, dur=sig.duration_seconds))
            continue
        res = ext.extract(proc)
        row = dict(zip(res["feature_names"], res["feature_vector"]))
        row.update(recording_id=sig.recording_id,
                   canonical_label=src["label"].value,
                   dataset_id=src["dataset_id"],
                   sensor_modality=src["sensor"].value,
                   sampling_rate_hz=sig.sampling_rate_hz,
                   duration_s=round(sig.duration_seconds, 3),
                   group_id=sig.group_id,
                   nan_count=res["nan_count"])
        rows.append(row)
        audit.append(dict(recording_id=sig.recording_id, dataset_id=src["dataset_id"],
                           label=src["label"].value, status=qr.status.value,
                           reason="", sr=sig.sampling_rate_hz, dur=round(sig.duration_seconds,3)))
    except Exception as e:
        failed += 1

df = pd.DataFrame(rows)
df.to_csv(OUT / "all_features.csv", index=False)
pd.DataFrame(audit).to_csv(OUT / "audit.csv", index=False)
print(f"\nDone. Extracted: {len(df)} | Quarantined: {quarantined} | Failed: {failed}")
print(f"Label dist: {df['canonical_label'].value_counts().to_dict()}")
print(f"Saved: {OUT}/all_features.csv")
