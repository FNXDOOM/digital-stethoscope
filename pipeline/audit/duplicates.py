"""
Duplicate detection for the recording manifest.

Two detection modes:
1. Exact duplicate: identical SHA-256 hash
2. Near-duplicate: Pearson correlation > 0.999 between signal samples
   (computed on a fixed-length prefix to bound cost; only within same dataset+label)

Near-duplicate detection is O(n^2) within each group — use only on reasonably
sized groups or disable with detect_near=False.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterator

import numpy as np

from pipeline.models import DuplicateReport, RecordingRecord

logger = logging.getLogger(__name__)

_NEAR_DUP_CORRELATION_THRESHOLD = 0.999
_NEAR_DUP_SAMPLE_LENGTH = 8000  # first 1 second at 8 kHz


def detect_exact_duplicates(
    records: list[RecordingRecord],
) -> list[DuplicateReport]:
    """Find pairs with identical SHA-256 hashes."""
    reports: list[DuplicateReport] = []
    seen: dict[str, str] = {}  # sha256 → recording_id

    for rec in records:
        if rec.file_sha256 is None:
            continue
        if rec.file_sha256 in seen:
            reports.append(DuplicateReport(
                recording_id_a=seen[rec.file_sha256],
                recording_id_b=rec.recording_id,
                duplicate_type="exact",
                shared_sha256=rec.file_sha256,
            ))
        else:
            seen[rec.file_sha256] = rec.recording_id

    logger.info("Exact duplicates found: %d", len(reports))
    return reports


def detect_near_duplicates(
    records: list[RecordingRecord],
    signal_loader: Callable[[Path], tuple[np.ndarray, int]],
    sample_length: int = _NEAR_DUP_SAMPLE_LENGTH,
) -> Iterator[DuplicateReport]:
    """
    Find near-duplicate pairs by correlation within same (dataset_id, canonical_label) group.

    This is expensive. Only call after exact duplicate removal.
    Logs a warning when group size exceeds 100 (O(n^2) cost).
    """
    # Group by dataset + label to limit comparison scope
    groups: dict[str, list[RecordingRecord]] = defaultdict(list)
    for rec in records:
        key = f"{rec.dataset_id}_{rec.canonical_label}"
        groups[key].append(rec)

    for group_key, group_records in groups.items():
        if len(group_records) > 200:
            logger.warning(
                "Near-duplicate check skipped for group '%s' (size=%d > 200). "
                "Run with --no-near-dup to suppress this warning.",
                group_key, len(group_records),
            )
            continue
        if len(group_records) > 100:
            logger.warning(
                "Near-duplicate check on group '%s' (size=%d) is O(n^2) — may be slow.",
                group_key, len(group_records),
            )

        # Load prefix signals
        signals: dict[str, np.ndarray] = {}
        for rec in group_records:
            try:
                sig, _ = signal_loader(Path(rec.source_file))
                sig = np.asarray(sig, dtype=np.float64).flatten()[:sample_length]
                if len(sig) > 0:
                    signals[rec.recording_id] = sig
            except Exception as exc:
                logger.debug("Could not load signal for near-dup check %s: %s", rec.recording_id, exc)

        ids = list(signals.keys())
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a = signals[ids[i]]
                b = signals[ids[j]]
                min_len = min(len(a), len(b))
                if min_len < 100:
                    continue
                a_c = a[:min_len]
                b_c = b[:min_len]
                try:
                    std_a = np.std(a_c)
                    std_b = np.std(b_c)
                    if std_a < 1e-10 or std_b < 1e-10:
                        continue
                    corr = float(np.corrcoef(a_c, b_c)[0, 1])
                    if corr > _NEAR_DUP_CORRELATION_THRESHOLD:
                        yield DuplicateReport(
                            recording_id_a=ids[i],
                            recording_id_b=ids[j],
                            duplicate_type="near",
                            similarity_score=round(corr, 6),
                        )
                except Exception as exc:
                    logger.debug("Correlation computation failed: %s", exc)
