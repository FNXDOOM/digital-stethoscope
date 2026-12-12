"""Tests for quality checker and duplicate detector."""
from __future__ import annotations
import io
import numpy as np
import pytest
import soundfile as sf
from pathlib import Path
from pipeline.audit.quality import QualityChecker
from pipeline.audit.duplicates import detect_exact_duplicates, detect_near_duplicates
from pipeline.models import RecordingRecord, FileFormat, CanonicalLabel, SensorModality, ValidationStatus


def _make_record(tmp_path, signal, sr, label="normal", sha=None):
    buf = io.BytesIO()
    sf.write(buf, signal, sr, subtype="PCM_16", format="WAV")
    p = tmp_path / f"rec_{abs(hash(signal.tobytes()))}.wav"
    p.write_bytes(buf.getvalue())
    import hashlib
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    return RecordingRecord(
        recording_id=f"test_{h[:12]}",
        dataset_id="test",
        source_file=str(p),
        file_sha256=sha or h,
        file_format=FileFormat.WAV,
        file_size=p.stat().st_size,
        canonical_label=label,
        sampling_rate_hz=sr,
        sample_count=len(signal),
        channel_count=1,
        duration_seconds=round(len(signal)/sr, 4),
    )


def _loader(path: Path):
    sig, sr = sf.read(str(path), always_2d=False)
    return np.asarray(sig, dtype=np.float64).flatten(), sr


class TestQualityChecker:
    def test_good_signal_scores_1(self, tmp_path):
        sr = 8000
        sig = np.sin(2*np.pi*440*np.linspace(0,1,sr))
        rec = _make_record(tmp_path, sig, sr)
        report = QualityChecker().check(rec, _loader)
        assert report.quality_score >= 0.9
        assert not report.quarantine

    def test_constant_signal_flagged(self, tmp_path):
        sr = 8000
        sig = np.zeros(sr)
        rec = _make_record(tmp_path, sig, sr)
        report = QualityChecker().check(rec, _loader)
        assert report.is_constant
        assert any(i.issue_type == "constant_signal" for i in report.issues)

    def test_clipping_flagged(self, tmp_path):
        sr = 8000
        sig = np.ones(sr)  # all at max → 100% clipping
        rec = _make_record(tmp_path, sig, sr)
        report = QualityChecker().check(rec, _loader)
        assert report.is_clipped

    def test_empty_file_quarantined(self, tmp_path):
        p = tmp_path / "empty.wav"
        p.write_bytes(b"")
        rec = RecordingRecord(
            recording_id="test_empty",
            dataset_id="test",
            source_file=str(p),
            file_format=FileFormat.WAV,
            file_size=0,
            canonical_label="normal",
        )
        report = QualityChecker().check(rec, _loader)
        assert report.is_empty
        assert report.quarantine
        assert report.quarantine_reason is not None

    def test_corrupt_file_quarantined(self, tmp_path):
        p = tmp_path / "corrupt.wav"
        p.write_bytes(b"RIFF\x00\x00\x00\x00garbage")
        rec = RecordingRecord(
            recording_id="test_corrupt",
            dataset_id="test",
            source_file=str(p),
            file_format=FileFormat.WAV,
            file_size=len(p.read_bytes()),
            canonical_label="normal",
        )
        report = QualityChecker().check(rec, _loader)
        assert report.is_corrupt
        assert report.quarantine

    def test_quality_score_weighted_correctly(self, tmp_path):
        sr = 8000
        sig = np.zeros(sr)  # constant
        rec = _make_record(tmp_path, sig, sr)
        report = QualityChecker().check(rec, _loader)
        # constant reduces score by 0.15
        assert report.quality_score <= 0.85 + 1e-6


class TestDuplicateDetector:
    def test_exact_duplicate_detected(self, tmp_path):
        sr = 8000
        sig = np.sin(2*np.pi*440*np.linspace(0,1,sr))
        buf = io.BytesIO()
        sf.write(buf, sig, sr, subtype="PCM_16", format="WAV")
        wav_bytes = buf.getvalue()

        p1 = tmp_path / "a.wav"
        p2 = tmp_path / "b.wav"
        p1.write_bytes(wav_bytes)
        p2.write_bytes(wav_bytes)

        import hashlib
        sha = hashlib.sha256(wav_bytes).hexdigest()
        r1 = RecordingRecord(recording_id="test_aaa", dataset_id="test", source_file=str(p1), file_sha256=sha, canonical_label="normal")
        r2 = RecordingRecord(recording_id="test_bbb", dataset_id="test", source_file=str(p2), file_sha256=sha, canonical_label="normal")

        dups = detect_exact_duplicates([r1, r2])
        assert len(dups) == 1
        assert dups[0].duplicate_type == "exact"
        assert dups[0].shared_sha256 == sha

    def test_no_false_exact_duplicate(self, tmp_path):
        sr = 8000
        sig1 = np.sin(2*np.pi*440*np.linspace(0,1,sr))
        sig2 = np.sin(2*np.pi*880*np.linspace(0,1,sr))
        r1 = _make_record(tmp_path, sig1, sr)
        r2 = _make_record(tmp_path, sig2, sr)
        dups = detect_exact_duplicates([r1, r2])
        assert len(dups) == 0

    def test_near_duplicate_detected(self, tmp_path):
        sr = 8000
        base = np.sin(2*np.pi*440*np.linspace(0,1,sr))
        near = base + np.random.RandomState(0).normal(0, 1e-6, sr)
        r1 = _make_record(tmp_path, base, sr)
        r2 = _make_record(tmp_path, near, sr)
        dups = list(detect_near_duplicates([r1, r2], _loader))
        assert len(dups) == 1
        assert dups[0].duplicate_type == "near"
        assert dups[0].similarity_score > 0.999
