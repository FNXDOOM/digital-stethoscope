"""
Artifact generator.

All artifacts are derived from actual audited manifests.
No statistics are fabricated.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


class ArtifactGenerator:
    """
    Generates all required dataset artifact files from the recording manifest.

    Inputs:
      manifest_df          : pd.DataFrame — the full recording manifest
      quality_df           : pd.DataFrame — quality report rows
      duplicate_df         : pd.DataFrame — duplicate pairs
      splits_dir           : Path — directory containing train/val/test manifests
      out_dir              : Path — output directory for artifacts

    Call generate() to produce all artifacts.
    """

    def __init__(
        self,
        manifest_df: pd.DataFrame,
        quality_df: pd.DataFrame,
        duplicate_df: pd.DataFrame,
        splits_dir: Path,
        out_dir: Path,
    ):
        self.manifest = manifest_df
        self.quality = quality_df
        self.duplicates = duplicate_df
        self.splits_dir = Path(splits_dir)
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def generate(self) -> list[Path]:
        """Generate all artifacts. Returns list of created file paths."""
        created: list[Path] = []
        created += self._write_manifest()
        created += self._write_distributions()
        created += self._write_quality_reports()
        created += self._write_dataset_inventory()
        created += self._write_dataset_card()
        created += self._write_dataset_summary_tex()
        return created

    # -------------------------------------------------------------------
    # Manifest
    # -------------------------------------------------------------------

    def _write_manifest(self) -> list[Path]:
        paths = []
        csv_path = self.out_dir / "recording_manifest.csv"
        parquet_path = self.out_dir / "recording_manifest.parquet"
        self.manifest.to_csv(csv_path, index=False)
        paths.append(csv_path)
        try:
            self.manifest.to_parquet(parquet_path, index=False)
            paths.append(parquet_path)
        except Exception as exc:
            logger.warning("Could not write Parquet (pyarrow required): %s", exc)
        logger.info("Wrote recording_manifest: %d records", len(self.manifest))
        return paths

    # -------------------------------------------------------------------
    # Distributions
    # -------------------------------------------------------------------

    def _write_distributions(self) -> list[Path]:
        paths = []

        def _write_dist(col: str, filename: str) -> None:
            if col in self.manifest.columns:
                dist = (
                    self.manifest[col]
                    .value_counts(dropna=False)
                    .rename_axis(col)
                    .reset_index(name="count")
                )
                p = self.out_dir / filename
                dist.to_csv(p, index=False)
                paths.append(p)

        _write_dist("canonical_label", "class_distribution.csv")
        _write_dist("sensor_modality", "sensor_distribution.csv")
        _write_dist("sampling_rate_hz", "sampling_rate_distribution.csv")
        _write_dist("pipe_material", "pipe_material_distribution.csv")

        # Duration distribution (binned)
        if "duration_seconds" in self.manifest.columns:
            dur = self.manifest["duration_seconds"].dropna()
            if len(dur) > 0:
                bins = [0, 1, 2, 5, 10, 30, 60, float("inf")]
                labels = ["<1s", "1-2s", "2-5s", "5-10s", "10-30s", "30-60s", ">60s"]
                binned = pd.cut(dur, bins=bins, labels=labels, right=False)
                dur_dist = binned.value_counts().rename_axis("duration_bin").reset_index(name="count")
                p = self.out_dir / "duration_distribution.csv"
                dur_dist.to_csv(p, index=False)
                paths.append(p)

        return paths

    # -------------------------------------------------------------------
    # Quality reports
    # -------------------------------------------------------------------

    def _write_quality_reports(self) -> list[Path]:
        paths = []

        # Missing metadata report
        nullable_cols = [
            "sampling_rate_hz", "sample_count", "channel_count", "duration_seconds",
            "pipe_material", "pipe_diameter_mm", "sensor_modality", "group_id",
        ]
        missing_rows = []
        for col in nullable_cols:
            if col in self.manifest.columns:
                null_mask = self.manifest[col].isna() | (self.manifest[col] == "null")
                n_missing = int(null_mask.sum())
                if n_missing > 0:
                    missing_rows.append({
                        "field": col,
                        "missing_count": n_missing,
                        "missing_pct": round(100 * n_missing / len(self.manifest), 2),
                    })
        missing_df = pd.DataFrame(missing_rows)
        p = self.out_dir / "missing_metadata_report.csv"
        missing_df.to_csv(p, index=False)
        paths.append(p)

        # Quarantine report
        if len(self.quality) > 0:
            quarantine_df = self.quality[self.quality.get("quarantine", False) == True] if "quarantine" in self.quality.columns else pd.DataFrame()
            p = self.out_dir / "quarantine_report.csv"
            quarantine_df.to_csv(p, index=False)
            paths.append(p)

            # Full quality report
            p2 = self.out_dir / "quality_report.csv"
            self.quality.to_csv(p2, index=False)
            paths.append(p2)

        # Duplicate report
        if len(self.duplicates) > 0:
            p = self.out_dir / "duplicate_report.csv"
            self.duplicates.to_csv(p, index=False)
            paths.append(p)

        # JSON quality summary
        summary = self._build_quality_summary()
        p = self.out_dir / "dataset_quality_report.json"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, default=str)
        paths.append(p)

        return paths

    def _build_quality_summary(self) -> dict:
        total = len(self.manifest)
        quarantined = 0
        if len(self.quality) > 0 and "quarantine" in self.quality.columns:
            quarantined = int(self.quality["quarantine"].sum())
        valid = total - quarantined
        exact_dups = int((self.duplicates["duplicate_type"] == "exact").sum()) if len(self.duplicates) > 0 else 0
        near_dups = int((self.duplicates["duplicate_type"] == "near").sum()) if len(self.duplicates) > 0 else 0

        label_dist: dict = {}
        if "canonical_label" in self.manifest.columns:
            label_dist = self.manifest["canonical_label"].value_counts(dropna=False).to_dict()

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_records": total,
            "valid_records": valid,
            "quarantined_records": quarantined,
            "exact_duplicates": exact_dups,
            "near_duplicates": near_dups,
            "canonical_label_distribution": {str(k): int(v) for k, v in label_dist.items()},
            "datasets_present": sorted(self.manifest["dataset_id"].unique().tolist()) if "dataset_id" in self.manifest.columns else [],
        }

    # -------------------------------------------------------------------
    # Dataset inventory
    # -------------------------------------------------------------------

    def _write_dataset_inventory(self) -> list[Path]:
        inventory: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "datasets": []}
        if "dataset_id" in self.manifest.columns:
            for dataset_id, group in self.manifest.groupby("dataset_id"):
                entry = {
                    "dataset_id": dataset_id,
                    "record_count": len(group),
                    "source_doi": group["source_doi"].dropna().iloc[0] if "source_doi" in group.columns and group["source_doi"].notna().any() else None,
                    "license": group["license"].dropna().iloc[0] if "license" in group.columns and group["license"].notna().any() else None,
                    "canonical_label_distribution": group["canonical_label"].value_counts(dropna=False).to_dict() if "canonical_label" in group.columns else {},
                    "sensor_modalities": group["sensor_modality"].value_counts(dropna=False).to_dict() if "sensor_modality" in group.columns else {},
                    "sampling_rates_hz": group["sampling_rate_hz"].dropna().unique().tolist() if "sampling_rate_hz" in group.columns else [],
                }
                inventory["datasets"].append(entry)

        p = self.out_dir / "dataset_inventory.json"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(inventory, f, indent=2, default=str)
        return [p]

    # -------------------------------------------------------------------
    # Dataset card (Markdown)
    # -------------------------------------------------------------------

    def _write_dataset_card(self) -> list[Path]:
        total = len(self.manifest)
        label_dist: dict = {}
        if "canonical_label" in self.manifest.columns:
            label_dist = self.manifest["canonical_label"].value_counts(dropna=False).to_dict()

        datasets_md = ""
        if "dataset_id" in self.manifest.columns:
            for dataset_id, group in self.manifest.groupby("dataset_id"):
                doi = group["source_doi"].dropna().iloc[0] if "source_doi" in group.columns and group["source_doi"].notna().any() else "N/A"
                datasets_md += f"- **{dataset_id}**: {len(group)} recordings | DOI: {doi}\n"

        card = f"""# Digital Stethoscope 2.0 — Dataset Card

Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}

## Overview

This dataset card describes the aggregated recording manifest for Digital Stethoscope 2.0.
All statistics are derived from actual file inspection. No metadata is fabricated.

## Constituent Datasets

{datasets_md}

## Total Records

{total} recordings

## Canonical Label Distribution

{chr(10).join(f'- {k}: {v}' for k, v in label_dist.items())}

## Label Harmonization

| Original Label | Canonical Label |
|----------------|-----------------|
| leak, LC, CC, GL, OL | leak |
| no_leak, NL, No-Leak | normal |
| alarm, dog, drilling, ... | environmental_noise |
| (undetermined) | unknown |

Environmental noise is kept separately identifiable and is not forced into normal/leak.

## Usage

```bash
# Discover and audit
python -m pipeline.cli.main discover --root datasets/raw --out datasets/manifests
python -m pipeline.cli.main audit --manifest datasets/manifests/recording_manifest.csv

# Generate splits
python -m pipeline.cli.main split --manifest datasets/manifests/recording_manifest.csv --out datasets/splits

# Generate full report
python -m pipeline.cli.main report --manifest datasets/manifests/recording_manifest.csv
```

## Licenses

See `source_doi` and `license` fields per recording in the manifest.
Raw archives must not be redistributed without verifying dataset-specific license terms.

## Limitations

See `datasets/manifests/split_integrity_report.json` for grouping limitations.
See `datasets/manifests/quarantine_report.csv` for excluded records.
"""
        p = self.out_dir / "dataset_card.md"
        with open(p, "w", encoding="utf-8") as f:
            f.write(card)
        return [p]

    # -------------------------------------------------------------------
    # LaTeX summary
    # -------------------------------------------------------------------

    def _write_dataset_summary_tex(self) -> list[Path]:
        total = len(self.manifest)
        label_rows = ""
        if "canonical_label" in self.manifest.columns:
            for label, count in self.manifest["canonical_label"].value_counts(dropna=False).items():
                label_rows += f"  {label} & {count} \\\\\n"

        tex = r"""\begin{table}[h]
\centering
\caption{Dataset Recording Summary — Digital Stethoscope 2.0}
\label{tab:dataset-summary}
\begin{tabular}{lr}
\toprule
\textbf{Canonical Label} & \textbf{Count} \\
\midrule
""" + label_rows + r"""\midrule
\textbf{Total} & \textbf{""" + str(total) + r"""} \\
\bottomrule
\end{tabular}
\begin{tablenotes}
\small
\item All counts are from verified file inspection. Generated: """ + datetime.now(timezone.utc).strftime('%Y-%m-%d') + r"""
\end{tablenotes}
\end{table}
"""
        p = self.out_dir / "dataset_summary.tex"
        with open(p, "w", encoding="utf-8") as f:
            f.write(tex)
        return [p]
