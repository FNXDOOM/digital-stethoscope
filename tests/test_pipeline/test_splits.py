"""Tests for leakage-safe partitioning."""
from __future__ import annotations
import io
import json
import numpy as np
import pandas as pd
import pytest
import soundfile as sf
from pathlib import Path
from pipeline.splits.partitioner import GroupedPartitioner


def _make_manifest(tmp_path: Path, n_records=60, with_groups=True) -> Path:
    rng = np.random.RandomState(0)
    rows = []
    for i in range(n_records):
        label = "leak" if i % 2 == 0 else "normal"
        group = f"g{i // 3}" if with_groups else None
        rows.append({
            "recording_id": f"test_{i:04d}",
            "dataset_id": "test",
            "canonical_label": label,
            "group_id": group,
            "validation_status": "valid",
            "source_file": f"/fake/rec_{i}.wav",
        })
    df = pd.DataFrame(rows)
    p = tmp_path / "recording_manifest.csv"
    df.to_csv(p, index=False)
    return p


class TestGroupedPartitioner:
    def test_splits_sum_to_total(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60)
        p = GroupedPartitioner(manifest, tmp_path / "splits", random_seed=42)
        report = p.run()
        assert report["train_count"] + report["validation_count"] + report["test_count"] == report["total_valid_records"]

    def test_no_group_overlap_with_groups(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60, with_groups=True)
        p = GroupedPartitioner(manifest, tmp_path / "splits", random_seed=42)
        report = p.run()
        assert not report["group_leakage_detected"]

    def test_fallback_warning_without_groups(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60, with_groups=False)
        p = GroupedPartitioner(manifest, tmp_path / "splits", random_seed=42)
        report = p.run()
        assert len(report["limitations"]) > 0
        assert "recording-level" in report["limitations"][0].lower()

    def test_seed_recorded_in_report(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60)
        p = GroupedPartitioner(manifest, tmp_path / "splits", random_seed=99)
        report = p.run()
        assert report["random_seed"] == 99

    def test_manifests_written(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60)
        out = tmp_path / "splits"
        GroupedPartitioner(manifest, out, random_seed=42).run()
        assert (out / "train_manifest.csv").exists()
        assert (out / "validation_manifest.csv").exists()
        assert (out / "test_manifest.csv").exists()
        assert (out / "split_integrity_report.json").exists()

    def test_integrity_report_json_valid(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60)
        out = tmp_path / "splits"
        GroupedPartitioner(manifest, out, random_seed=42).run()
        with open(out / "split_integrity_report.json") as f:
            data = json.load(f)
        assert "train_count" in data
        assert "group_leakage_detected" in data

    def test_label_distribution_in_report(self, tmp_path):
        manifest = _make_manifest(tmp_path, n_records=60)
        out = tmp_path / "splits"
        report = GroupedPartitioner(manifest, out, random_seed=42).run()
        assert "leak" in report["train_label_distribution"] or "normal" in report["train_label_distribution"]
