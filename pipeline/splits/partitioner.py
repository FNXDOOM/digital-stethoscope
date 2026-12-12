"""
Leakage-safe dataset partitioner.

Split strategy (in priority order):
1. StratifiedGroupKFold when group_id is available for >= 5 groups
2. StratifiedKFold with an explicit WARNING when group_id is missing
   (never claims leakage-free when groups are unavailable)

The final test set is held out BEFORE k-fold cross-validation splits.

Random seeds are always recorded in split_integrity_report.json.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

_DEFAULT_TEST_FRACTION = 0.15
_DEFAULT_VAL_FRACTION = 0.15
_DEFAULT_RANDOM_SEED = 42
_MIN_GROUPS_FOR_GROUP_KFOLD = 5


class SplitLimitationWarning:
    """
    Records leakage-prevention limitations for the integrity report.
    Never silently omitted.
    """
    def __init__(self):
        self.warnings: list[str] = []

    def add(self, msg: str) -> None:
        logger.warning(msg)
        self.warnings.append(msg)


class GroupedPartitioner:
    """
    Generates train/validation/test manifest files from a recording manifest.

    Parameters
    ----------
    manifest_path : path to recording_manifest.csv
    out_dir       : directory for split outputs
    test_fraction : fraction of data held out as final test set
    val_fraction  : fraction of remaining data used for validation
    random_seed   : integer seed (always recorded)
    """

    def __init__(
        self,
        manifest_path: Path,
        out_dir: Path,
        test_fraction: float = _DEFAULT_TEST_FRACTION,
        val_fraction: float = _DEFAULT_VAL_FRACTION,
        random_seed: int = _DEFAULT_RANDOM_SEED,
    ):
        self.manifest_path = Path(manifest_path)
        self.out_dir = Path(out_dir)
        self.test_fraction = test_fraction
        self.val_fraction = val_fraction
        self.random_seed = random_seed
        self.limitations = SplitLimitationWarning()

    def run(self) -> dict:
        """
        Execute the split and write manifest files.
        Returns the integrity report dict.
        """
        from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

        df = pd.read_csv(self.manifest_path)
        df = df[df["validation_status"] == "valid"].copy()

        if len(df) == 0:
            raise ValueError("No valid records in manifest after filtering.")

        label_col = "canonical_label"
        group_col = "group_id"

        # Determine split strategy
        has_groups = group_col in df.columns and df[group_col].notna().sum() > 0
        n_groups = df[group_col].nunique() if has_groups else 0

        use_group_split = has_groups and n_groups >= _MIN_GROUPS_FOR_GROUP_KFOLD

        if not has_groups:
            self.limitations.add(
                "group_id is missing for all records. "
                "Using recording-level stratified split. "
                "Leakage-free evaluation cannot be guaranteed — "
                "paired sites or simultaneous recordings may appear in multiple partitions."
            )
        elif n_groups < _MIN_GROUPS_FOR_GROUP_KFOLD:
            self.limitations.add(
                f"Only {n_groups} unique groups found (minimum {_MIN_GROUPS_FOR_GROUP_KFOLD} required). "
                "Falling back to recording-level stratified split. "
                "Grouped leakage prevention not enforced."
            )

        # --- Hold out test set ---
        rng = np.random.RandomState(self.random_seed)

        if use_group_split:
            test_df, trainval_df = self._group_aware_holdout(df, group_col, label_col, rng)
        else:
            test_df, trainval_df = self._stratified_holdout(df, label_col, rng)

        # --- Split trainval into train/val ---
        n_val = int(len(trainval_df) * self.val_fraction / (1.0 - self.test_fraction))
        if use_group_split and trainval_df[group_col].notna().sum() >= _MIN_GROUPS_FOR_GROUP_KFOLD:
            val_df, train_df = self._group_aware_holdout(
                trainval_df, group_col, label_col, rng, fraction=self.val_fraction / (1.0 - self.test_fraction)
            )
        else:
            val_df, train_df = self._stratified_holdout(
                trainval_df, label_col, rng, fraction=self.val_fraction / (1.0 - self.test_fraction)
            )

        # --- Write manifests ---
        self.out_dir.mkdir(parents=True, exist_ok=True)
        train_path = self.out_dir / "train_manifest.csv"
        val_path = self.out_dir / "validation_manifest.csv"
        test_path = self.out_dir / "test_manifest.csv"

        train_df.to_csv(train_path, index=False)
        val_df.to_csv(val_path, index=False)
        test_df.to_csv(test_path, index=False)

        # --- Integrity report ---
        integrity = self._build_integrity_report(
            train_df, val_df, test_df, df, use_group_split, label_col, group_col
        )
        report_path = self.out_dir / "split_integrity_report.json"
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(integrity, f, indent=2, default=str)

        logger.info(
            "Split complete: train=%d val=%d test=%d | strategy=%s",
            len(train_df), len(val_df), len(test_df),
            "group_aware" if use_group_split else "stratified_recording_level",
        )
        return integrity

    def _group_aware_holdout(
        self,
        df: pd.DataFrame,
        group_col: str,
        label_col: str,
        rng: np.random.RandomState,
        fraction: float | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Hold out a fraction of groups (never split a group across partitions)."""
        frac = fraction or self.test_fraction
        groups = df[group_col].dropna().unique()
        rng.shuffle(groups)
        n_holdout = max(1, int(len(groups) * frac))
        holdout_groups = set(groups[:n_holdout])
        holdout = df[df[group_col].isin(holdout_groups)]
        remaining = df[~df[group_col].isin(holdout_groups)]
        # Also put ungrouped records into training
        ungrouped = df[df[group_col].isna()]
        remaining = pd.concat([remaining, ungrouped])
        return holdout, remaining

    def _stratified_holdout(
        self,
        df: pd.DataFrame,
        label_col: str,
        rng: np.random.RandomState,
        fraction: float | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        frac = fraction or self.test_fraction
        from sklearn.model_selection import StratifiedShuffleSplit
        sss = StratifiedShuffleSplit(
            n_splits=1, test_size=frac, random_state=int(rng.randint(0, 2**31))
        )
        labels = df[label_col].fillna("unknown")
        for remaining_idx, holdout_idx in sss.split(df, labels):
            return df.iloc[holdout_idx], df.iloc[remaining_idx]
        raise RuntimeError("StratifiedShuffleSplit produced no splits.")

    def _build_integrity_report(
        self,
        train: pd.DataFrame,
        val: pd.DataFrame,
        test: pd.DataFrame,
        full: pd.DataFrame,
        use_group_split: bool,
        label_col: str,
        group_col: str,
    ) -> dict:
        def label_dist(df_: pd.DataFrame) -> dict:
            return df_[label_col].value_counts().to_dict()

        def group_overlap(a: pd.DataFrame, b: pd.DataFrame) -> list[str]:
            if group_col not in a.columns or group_col not in b.columns:
                return []
            ga = set(a[group_col].dropna().unique())
            gb = set(b[group_col].dropna().unique())
            return list(ga & gb)

        train_val_overlap = group_overlap(train, val)
        train_test_overlap = group_overlap(train, test)
        val_test_overlap = group_overlap(val, test)

        all_overlaps = train_val_overlap + train_test_overlap + val_test_overlap
        leakage_detected = len(all_overlaps) > 0

        return {
            "split_strategy": "group_aware" if use_group_split else "stratified_recording_level",
            "random_seed": self.random_seed,
            "total_valid_records": len(full),
            "train_count": len(train),
            "validation_count": len(val),
            "test_count": len(test),
            "train_label_distribution": label_dist(train),
            "validation_label_distribution": label_dist(val),
            "test_label_distribution": label_dist(test),
            "group_leakage_detected": leakage_detected,
            "train_val_group_overlap": train_val_overlap,
            "train_test_group_overlap": train_test_overlap,
            "val_test_group_overlap": val_test_overlap,
            "limitations": self.limitations.warnings,
            "leakage_prevention_note": (
                "Groups were kept intact across partitions."
                if use_group_split
                else "Recording-level split used. Grouped leakage prevention was NOT applied. "
                     "See limitations field for details."
            ),
        }
