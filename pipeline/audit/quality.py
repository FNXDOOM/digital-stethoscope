"""
Data quality checker.

Quality score weights (sum = 1.0):
  not_empty:         0.20
  not_corrupt:       0.25
  not_constant:      0.15
  not_clipped:       0.10
  no_nan_inf:        0.15
  channel_count_ok:  0.05
  duration_ok:       0.10

A record is quarantined (never silently removed) if:
  - is_empty OR is_corrupt OR has_nan_inf
Score < 0.5 is flagged as WARNING but not automatically quarantined.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

import numpy as np

from pipeline.models import (
    QualityIssue,
    QualityReport,
    RecordingRecord,
    ValidationStatus,
)

logger = logging.getLogger(__name__)

_CLIPPING_THRESHOLD = 0.01   # fraction of samples allowed at ±max
_CONSTANT_STD_THRESH = 1e-10

_WEIGHTS = {
    "not_empty": 0.20,
    "not_corrupt": 0.25,
    "not_constant": 0.15,
    "not_clipped": 0.10,
    "no_nan_inf": 0.15,
    "channel_count_ok": 0.05,
    "duration_ok": 0.10,
}
# Remaining weight (0.0) reserved for future checks — total currently 1.0


class QualityChecker:
    """
    Runs all checks on a RecordingRecord + its decoded signal.

    Usage:
        checker = QualityChecker()
        report = checker.check(record, signal_loader_fn)

    signal_loader_fn: Callable[[Path], tuple[np.ndarray, int]]
      Should return (signal, sampling_rate_hz).
      If it raises, the record is marked corrupt.
    """

    def check(
        self,
        record: RecordingRecord,
        signal_loader: Callable[[Path], tuple[np.ndarray, int]],
        expected_channels: int | None = None,
        expected_duration_range: tuple[float, float] | None = None,
    ) -> QualityReport:
        path = Path(record.source_file)
        issues: list[QualityIssue] = []

        # --- is_empty ---
        is_empty = path.stat().st_size == 0 if path.exists() else True
        if is_empty:
            issues.append(QualityIssue(
                recording_id=record.recording_id,
                issue_type="empty_file",
                severity="critical",
                description="File size is zero bytes.",
                value="0",
            ))

        # --- is_corrupt + signal checks ---
        is_corrupt = False
        is_constant = False
        is_clipped = False
        has_nan_inf = False
        signal: np.ndarray | None = None

        if not is_empty:
            try:
                signal, _ = signal_loader(path)
                signal = np.asarray(signal, dtype=np.float64).flatten()
            except Exception as exc:
                is_corrupt = True
                issues.append(QualityIssue(
                    recording_id=record.recording_id,
                    issue_type="corrupt_file",
                    severity="critical",
                    description=f"Failed to decode signal: {exc}",
                ))

        if signal is not None and len(signal) > 0:
            # NaN / Inf
            if not np.all(np.isfinite(signal)):
                has_nan_inf = True
                nan_count = int(np.sum(np.isnan(signal)))
                inf_count = int(np.sum(np.isinf(signal)))
                issues.append(QualityIssue(
                    recording_id=record.recording_id,
                    issue_type="nan_inf_values",
                    severity="critical",
                    description=f"Signal contains {nan_count} NaN and {inf_count} Inf values.",
                    value=f"nan={nan_count},inf={inf_count}",
                ))

            # Constant signal
            finite = signal[np.isfinite(signal)]
            if len(finite) > 1 and np.std(finite) < _CONSTANT_STD_THRESH:
                is_constant = True
                issues.append(QualityIssue(
                    recording_id=record.recording_id,
                    issue_type="constant_signal",
                    severity="warning",
                    description=f"Signal is constant (std={np.std(finite):.2e}).",
                    value=str(np.std(finite)),
                ))

            # Clipping
            if len(finite) > 0:
                max_val = float(np.max(np.abs(finite)))
                if max_val > 0:
                    clip_frac = float(np.mean(np.abs(finite) >= max_val * 0.9999))
                    if clip_frac > _CLIPPING_THRESHOLD:
                        is_clipped = True
                        issues.append(QualityIssue(
                            recording_id=record.recording_id,
                            issue_type="clipping",
                            severity="warning",
                            description=f"{clip_frac*100:.1f}% of samples are at or near ±max.",
                            value=f"{clip_frac:.4f}",
                        ))

        # --- channel count ---
        channel_count_ok = True
        if expected_channels is not None and record.channel_count is not None:
            if record.channel_count != expected_channels:
                channel_count_ok = False
                issues.append(QualityIssue(
                    recording_id=record.recording_id,
                    issue_type="unexpected_channels",
                    severity="warning",
                    description=f"Expected {expected_channels} channels, got {record.channel_count}.",
                    value=str(record.channel_count),
                ))

        # --- duration ---
        duration_ok = True
        if expected_duration_range is not None and record.duration_seconds is not None:
            lo, hi = expected_duration_range
            if not (lo <= record.duration_seconds <= hi):
                duration_ok = False
                issues.append(QualityIssue(
                    recording_id=record.recording_id,
                    issue_type="unexpected_duration",
                    severity="warning",
                    description=(
                        f"Duration {record.duration_seconds:.3f}s outside expected "
                        f"range [{lo}, {hi}]."
                    ),
                    value=str(record.duration_seconds),
                ))

        # --- quality score ---
        passed = {
            "not_empty": not is_empty,
            "not_corrupt": not is_corrupt,
            "not_constant": not is_constant,
            "not_clipped": not is_clipped,
            "no_nan_inf": not has_nan_inf,
            "channel_count_ok": channel_count_ok,
            "duration_ok": duration_ok,
        }
        quality_score = sum(w for k, w in _WEIGHTS.items() if passed.get(k, True))

        # --- quarantine decision ---
        quarantine = is_empty or is_corrupt or has_nan_inf
        quarantine_reason: str | None = None
        if quarantine:
            reasons = []
            if is_empty:
                reasons.append("empty_file")
            if is_corrupt:
                reasons.append("corrupt_file")
            if has_nan_inf:
                reasons.append("nan_inf_values")
            quarantine_reason = "; ".join(reasons)

        return QualityReport(
            recording_id=record.recording_id,
            source_file=record.source_file,
            is_empty=is_empty,
            is_corrupt=is_corrupt,
            is_constant=is_constant,
            is_clipped=is_clipped,
            has_nan_inf=has_nan_inf,
            channel_count_ok=channel_count_ok,
            duration_ok=duration_ok,
            quality_score=round(quality_score, 4),
            issues=issues,
            quarantine=quarantine,
            quarantine_reason=quarantine_reason,
        )

    def apply_to_record(
        self,
        record: RecordingRecord,
        report: QualityReport,
    ) -> RecordingRecord:
        """Return a copy of the record with validation_status updated."""
        updated = record.model_copy()
        updated.validation_status = (
            ValidationStatus.QUARANTINED if report.quarantine else ValidationStatus.VALID
        )
        return updated
