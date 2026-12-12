"""
Digital Stethoscope 2.0 — Dataset Engineering CLI

Commands:
  discover   Scan datasets/raw and produce recording_manifest.csv
  audit      Run quality checks and duplicate detection on a manifest
  split      Generate leakage-safe train/val/test partition manifests
  report     Generate all distribution and quality artifact files
  verify     Verify split integrity report (no group overlap check)

Usage:
  python -m pipeline.cli.main discover --root datasets/raw --out datasets/manifests
  python -m pipeline.cli.main audit   --manifest datasets/manifests/recording_manifest.csv
  python -m pipeline.cli.main split   --manifest datasets/manifests/recording_manifest.csv --out datasets/splits
  python -m pipeline.cli.main report  --manifest datasets/manifests/recording_manifest.csv --out datasets/manifests
  python -m pipeline.cli.main verify  --report datasets/splits/split_integrity_report.json
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ds2.cli")


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _resolve_adapter(dataset_id: str, root: Path):
    from pipeline.adapters.dongguan import DongguanAdapter
    from pipeline.adapters.hong_kong import HongKongAdapter
    from pipeline.adapters.experimental_testbed import ExperimentalTestbedAdapter
    from pipeline.adapters.ds_piezobench import DSPiezoBenchAdapter

    adapters = {
        "dongguan": DongguanAdapter,
        "hong_kong": HongKongAdapter,
        "experimental_testbed": ExperimentalTestbedAdapter,
        "ds_piezobench": DSPiezoBenchAdapter,
    }
    if dataset_id not in adapters:
        raise click.BadParameter(f"Unknown dataset_id '{dataset_id}'. "
                                 f"Valid: {list(adapters.keys())}")
    return adapters[dataset_id](root)


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------

@click.group()
def cli():
    """Digital Stethoscope 2.0 Dataset Engineering Pipeline."""
    pass


# ---------------------------------------------------------------------------
# discover
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--root", required=True, type=click.Path(exists=True), help="Path to datasets/raw/")
@click.option("--out", required=True, type=click.Path(), help="Output directory for manifests")
@click.option("--dataset", default=None, help="Process only one dataset_id (default: all)")
def discover(root: str, out: str, dataset: str | None):
    """
    Scan datasets/raw and emit recording_manifest.csv.

    Discovered datasets (auto-detected from subdirectory names):
      dongguan, hong_kong, experimental_testbed, ds_piezobench
    """
    from pipeline.models import ParseError, RecordingRecord

    root_path = Path(root)
    out_path = Path(out)
    out_path.mkdir(parents=True, exist_ok=True)

    dataset_dirs = {
        "dongguan": root_path / "dongguan",
        "hong_kong": root_path / "hong_kong",
        "experimental_testbed": root_path / "experimental_testbed",
        "ds_piezobench": root_path / "ds_piezobench",
    }

    if dataset:
        dataset_dirs = {k: v for k, v in dataset_dirs.items() if k == dataset}

    all_records: list[dict] = []
    all_errors: list[dict] = []

    for dataset_id, dataset_root in dataset_dirs.items():
        if not dataset_root.exists():
            logger.warning("Dataset root not found, skipping: %s", dataset_root)
            continue
        logger.info("Discovering %s at %s ...", dataset_id, dataset_root)
        try:
            adapter = _resolve_adapter(dataset_id, dataset_root)
        except Exception as exc:
            logger.error("Could not initialize adapter for %s: %s", dataset_id, exc)
            continue

        for item in adapter.discover():
            if isinstance(item, ParseError):
                all_errors.append(item.model_dump())
                logger.warning("PARSE ERROR [%s] %s: %s", dataset_id, item.source_file, item.error_message)
            elif isinstance(item, RecordingRecord):
                all_records.append(item.model_dump())

    # Write manifest
    manifest_df = pd.DataFrame(all_records)
    manifest_path = out_path / "recording_manifest.csv"
    manifest_df.to_csv(manifest_path, index=False)
    logger.info("Recording manifest written: %s (%d records)", manifest_path, len(manifest_df))

    # Write parse errors
    if all_errors:
        errors_df = pd.DataFrame(all_errors)
        errors_path = out_path / "parse_errors.csv"
        errors_df.to_csv(errors_path, index=False)
        logger.warning("Parse errors written: %s (%d errors)", errors_path, len(all_errors))

    # Summary
    if len(manifest_df) > 0:
        click.echo(f"\n=== Discovery Summary ===")
        click.echo(f"Total records:   {len(manifest_df)}")
        click.echo(f"Parse errors:    {len(all_errors)}")
        for ds, grp in manifest_df.groupby("dataset_id"):
            click.echo(f"  {ds}: {len(grp)} records")
    else:
        click.echo("No records discovered. Check that datasets/raw/ subdirectories exist and contain files.")


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--manifest", required=True, type=click.Path(exists=True), help="Path to recording_manifest.csv")
@click.option("--out", default=None, type=click.Path(), help="Output directory (default: manifest parent)")
@click.option("--no-near-dup", is_flag=True, default=False, help="Skip near-duplicate detection")
def audit(manifest: str, out: str | None, no_near_dup: bool):
    """
    Run quality checks and duplicate detection on a manifest.
    Writes quarantine_report.csv, duplicate_report.csv, dataset_quality_report.json.
    Never silently removes records — quarantined records are logged but kept in manifest.
    """
    from pipeline.audit.quality import QualityChecker
    from pipeline.audit.duplicates import detect_exact_duplicates, detect_near_duplicates
    from pipeline.models import RecordingRecord
    import soundfile as sf
    import numpy as np

    manifest_path = Path(manifest)
    out_path = Path(out) if out else manifest_path.parent

    df = pd.read_csv(manifest_path)
    logger.info("Loaded manifest: %d records", len(df))

    # Coerce all object columns to str to match Pydantic model expectations
    str_cols = ["dataset_version", "source_doi", "sensor_model", "measurement_unit",
                "pipe_material", "flow_rate", "leak_flow_rate", "environmental_condition",
                "recording_session_id", "original_recording_id", "site_id", "group_id",
                "quarantine_reason", "original_label", "canonical_label", "sensor_modality",
                "file_format", "metadata_quality", "validation_status", "license", "provenance",
                "original_recording_id", "file_sha256"]
    for col in str_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).where(df[col].notna() & (df[col].astype(str) != "nan"), None)

    def _row_to_kwargs(row: pd.Series) -> dict:
        """Convert a manifest row to RecordingRecord kwargs, coercing types correctly."""
        result = {}
        for k, v in row.items():
            if pd.isna(v) if not isinstance(v, str) else (v == "nan" or v == "None"):
                result[k] = None
            elif k in str_cols:
                result[k] = str(v)
            else:
                result[k] = v
        return result

    checker = QualityChecker()
    quality_rows = []

    def _load_signal(path: Path):
        try:
            sig, sr = sf.read(str(path), always_2d=False)
            return np.asarray(sig, dtype=np.float64).flatten(), sr
        except Exception:
            # RAW fallback
            sig_data = sf.read(
                str(path), channels=1, samplerate=8000,
                subtype="PCM_32", endian="LITTLE"
            )
            return np.asarray(sig_data[0], dtype=np.float64).flatten(), 8000

    for _, row in df.iterrows():
        rec = RecordingRecord(**_row_to_kwargs(row))
        try:
            report = checker.check(rec, _load_signal)
        except Exception as exc:
            logger.error("Quality check failed for %s: %s", rec.recording_id, exc)
            continue
        quality_rows.append(report.model_dump())

    quality_df = pd.DataFrame(quality_rows)

    # Update validation_status in manifest
    quarantine_ids = set()
    if len(quality_df) > 0 and "quarantine" in quality_df.columns:
        quarantine_ids = set(quality_df[quality_df["quarantine"] == True]["recording_id"].tolist())

    if "validation_status" in df.columns:
        df.loc[df["recording_id"].isin(quarantine_ids), "validation_status"] = "quarantined"
        df.loc[~df["recording_id"].isin(quarantine_ids) & (df["validation_status"] == "pending"), "validation_status"] = "valid"
        df.to_csv(manifest_path, index=False)
        logger.info("Updated manifest validation_status (%d quarantined)", len(quarantine_ids))

    # Write quality outputs
    out_path.mkdir(parents=True, exist_ok=True)
    q_path = out_path / "quality_report.csv"
    quality_df.to_csv(q_path, index=False)
    logger.info("Quality report written: %s", q_path)

    if len(quality_df) > 0 and "quarantine" in quality_df.columns:
        quar_df = quality_df[quality_df["quarantine"] == True]
        quar_path = out_path / "quarantine_report.csv"
        quar_df.to_csv(quar_path, index=False)
        logger.info("Quarantine report: %d records → %s", len(quar_df), quar_path)

    # Duplicate detection
    records = [
        RecordingRecord(**_row_to_kwargs(row))
        for _, row in df.iterrows()
    ]
    exact_dups = detect_exact_duplicates(records)
    dup_rows = [d.model_dump() for d in exact_dups]

    if not no_near_dup:
        logger.info("Running near-duplicate detection...")
        for dup in detect_near_duplicates(records, _load_signal):
            dup_rows.append(dup.model_dump())

    dup_df = pd.DataFrame(dup_rows)
    dup_path = out_path / "duplicate_report.csv"
    dup_df.to_csv(dup_path, index=False)
    logger.info("Duplicate report: %d pairs → %s", len(dup_df), dup_path)

    click.echo(f"\n=== Audit Summary ===")
    click.echo(f"Records audited:    {len(quality_df)}")
    click.echo(f"Quarantined:        {len(quarantine_ids)}")
    click.echo(f"Exact duplicates:   {len(exact_dups)}")
    click.echo(f"Near duplicates:    {len(dup_rows) - len(exact_dups)}")


# ---------------------------------------------------------------------------
# split
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--manifest", required=True, type=click.Path(exists=True))
@click.option("--out", required=True, type=click.Path())
@click.option("--test-frac", default=0.15, show_default=True, type=float)
@click.option("--val-frac", default=0.15, show_default=True, type=float)
@click.option("--seed", default=42, show_default=True, type=int)
def split(manifest: str, out: str, test_frac: float, val_frac: float, seed: int):
    """
    Generate leakage-safe train/validation/test splits.

    Uses StratifiedGroupKFold when group_id is available for >= 5 groups.
    Falls back to recording-level stratified split with an explicit warning.
    Random seed is recorded in split_integrity_report.json.
    """
    from pipeline.splits.partitioner import GroupedPartitioner

    partitioner = GroupedPartitioner(
        manifest_path=Path(manifest),
        out_dir=Path(out),
        test_fraction=test_frac,
        val_fraction=val_frac,
        random_seed=seed,
    )
    report = partitioner.run()

    click.echo(f"\n=== Split Summary ===")
    click.echo(f"Strategy:    {report['split_strategy']}")
    click.echo(f"Seed:        {report['random_seed']}")
    click.echo(f"Train:       {report['train_count']}")
    click.echo(f"Validation:  {report['validation_count']}")
    click.echo(f"Test:        {report['test_count']}")
    click.echo(f"Group leakage detected: {report['group_leakage_detected']}")
    if report.get("limitations"):
        click.echo("\nLimitations:")
        for lim in report["limitations"]:
            click.echo(f"  ⚠ {lim}")


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--manifest", required=True, type=click.Path(exists=True))
@click.option("--quality", default=None, type=click.Path(), help="Path to quality_report.csv")
@click.option("--duplicates", default=None, type=click.Path(), help="Path to duplicate_report.csv")
@click.option("--splits", default=None, type=click.Path(), help="Path to splits directory")
@click.option("--out", required=True, type=click.Path())
def report(manifest: str, quality: str | None, duplicates: str | None, splits: str | None, out: str):
    """Generate all distribution and quality artifact files."""
    from pipeline.artifacts.generator import ArtifactGenerator

    manifest_df = pd.read_csv(manifest)
    quality_df = pd.read_csv(quality) if quality and Path(quality).exists() else pd.DataFrame()
    dup_df = pd.read_csv(duplicates) if duplicates and Path(duplicates).exists() else pd.DataFrame()

    gen = ArtifactGenerator(
        manifest_df=manifest_df,
        quality_df=quality_df,
        duplicate_df=dup_df,
        splits_dir=Path(splits) if splits else Path(out),
        out_dir=Path(out),
    )
    created = gen.generate()
    click.echo(f"\n=== Generated {len(created)} artifacts ===")
    for p in created:
        click.echo(f"  {p}")


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--report", "report_path", required=True, type=click.Path(exists=True))
def verify(report_path: str):
    """Verify a split_integrity_report.json and report any group overlap."""
    with open(report_path, encoding="utf-8") as f:
        data = json.load(f)

    leakage = data.get("group_leakage_detected", False)
    click.echo(f"Strategy:              {data.get('split_strategy')}")
    click.echo(f"Group leakage detected: {leakage}")
    if leakage:
        click.echo(f"  train/val overlap:   {data.get('train_val_group_overlap')}")
        click.echo(f"  train/test overlap:  {data.get('train_test_group_overlap')}")
        click.echo(f"  val/test overlap:    {data.get('val_test_group_overlap')}")
        sys.exit(1)
    else:
        click.echo("No group overlap detected.")
        for lim in data.get("limitations", []):
            click.echo(f"⚠ {lim}")


if __name__ == "__main__":
    cli()
