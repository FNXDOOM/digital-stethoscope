"""
Process available dataset recordings and extract features.
Generates features.csv, features.parquet, and a processing report.
Uses first 50 recordings from each dataset to bound runtime.
"""
import sys, os, json, logging
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

logging.basicConfig(level=logging.WARNING)

from ml.preprocessing.signal_loader import load_signal
from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
from ml.features.feature_extractor import FeatureExtractor, FeatureConfig
from ml.signal_model import CanonicalLabel, SensorModality
from ml.preprocessing.signal_validator import SignalStatus

DATASETS_RAW = Path("datasets/raw")
OUT_DIR = Path("results/dsp")
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATASET_CONFIGS = {
    "dongguan": {
        "leaf_dirs": {"leak": CanonicalLabel.LEAK, "no_leak": CanonicalLabel.NORMAL,
                      "environmental_noise": CanonicalLabel.ENVIRONMENTAL_NOISE},
        "sensor": SensorModality.NOISE_LOGGER,
        "unit": None,
        "max_per_label": 20,
    },
    "hong_kong": {
        "leaf_dirs": {
            "hydrophones/Leak": CanonicalLabel.LEAK,
            "hydrophones/No-Leak": CanonicalLabel.NORMAL,
            "noise_loggers/Leak-Metal": CanonicalLabel.LEAK,
            "noise_loggers/NoLeak-Metal": CanonicalLabel.NORMAL,
        },
        "sensor": SensorModality.HYDROPHONE,
        "unit": None,
        "max_per_label": 10,
    },
}

preprocessing_cfg = PreprocessingConfig(
    remove_dc=True,
    filter_type="highpass",
    highpass_hz=10,
    filter_order=4,
    filter_mode="offline",
    normalization_mode="zscore",
    skip_invalid=True,
)

extractor = FeatureExtractor(FeatureConfig())
all_rows = []
report = {"datasets": {}, "total_processed": 0, "total_failed": 0, "total_quarantined": 0}

for dataset_id, cfg in DATASET_CONFIGS.items():
    ds_root = DATASETS_RAW / dataset_id
    if not ds_root.exists():
        print(f"  Skipping {dataset_id} — not found at {ds_root}")
        continue

    ds_report = {"processed": 0, "failed": 0, "quarantined": 0, "labels": {}}
    print(f"\nProcessing {dataset_id}...")

    for rel_dir, label in cfg["leaf_dirs"].items():
        sub_dir = ds_root / rel_dir
        if not sub_dir.exists():
            continue

        wav_files = sorted(sub_dir.glob("**/*.wav"))[:cfg["max_per_label"]]
        label_key = label.value
        ds_report["labels"].setdefault(label_key, 0)

        for wav_path in wav_files:
            try:
                signal = load_signal(
                    wav_path,
                    dataset_id=dataset_id,
                    sensor_modality=cfg["sensor"],
                    measurement_unit=cfg["unit"],
                    canonical_label=label,
                    source_provenance=f"{dataset_id}/{rel_dir}",
                )
                processed, quality_report = run_preprocessing(signal, preprocessing_cfg)

                if quality_report.status == SignalStatus.INVALID:
                    ds_report["quarantined"] += 1
                    continue

                result = extractor.extract(processed)
                row = dict(zip(result["feature_names"], result["feature_vector"]))
                row["recording_id"] = result["recording_id"]
                row["canonical_label"] = result["canonical_label"]
                row["dataset_id"] = dataset_id
                row["sampling_rate_hz"] = result["sampling_rate_hz"]
                row["nan_count"] = result["nan_count"]
                all_rows.append(row)
                ds_report["processed"] += 1
                ds_report["labels"][label_key] += 1

            except Exception as e:
                ds_report["failed"] += 1

    report["datasets"][dataset_id] = ds_report
    report["total_processed"] += ds_report["processed"]
    report["total_failed"] += ds_report["failed"]
    report["total_quarantined"] += ds_report["quarantined"]
    print(f"  {dataset_id}: {ds_report['processed']} processed, "
          f"{ds_report['failed']} failed, labels={ds_report['labels']}")

# Save features
if all_rows:
    import pandas as pd
    from ml.features.feature_registry import FEATURE_NAMES
    df = pd.DataFrame(all_rows)
    cols = ["recording_id", "canonical_label", "dataset_id", "sampling_rate_hz", "nan_count"] + FEATURE_NAMES
    df = df[[c for c in cols if c in df.columns]]
    df.to_csv(OUT_DIR / "extracted_features.csv", index=False)
    try:
        df.to_parquet(OUT_DIR / "extracted_features.parquet", index=False)
    except Exception:
        pass
    report["feature_csv"] = str(OUT_DIR / "extracted_features.csv")
    print(f"\nSaved {len(df)} feature rows to {OUT_DIR}/extracted_features.csv")
    print(f"Label distribution:\n{df['canonical_label'].value_counts().to_dict()}")

report_path = OUT_DIR / "processing_report.json"
with open(report_path, "w") as f:
    json.dump(report, f, indent=2)

print(f"\nTotal: {report['total_processed']} processed, "
      f"{report['total_failed']} failed, "
      f"{report['total_quarantined']} quarantined")
print(f"Report: {report_path}")
