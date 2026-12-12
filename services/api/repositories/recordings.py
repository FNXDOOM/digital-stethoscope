"""Recording repository — CRUD over the recordings table."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.models import Recording, RecordingQualityReport, SignalFeatures


class RecordingRepository:

    def __init__(self, db: Session):
        self.db = db

    # ── Create ───────────────────────────────────────────────────────────────

    def create(self, **kwargs) -> Recording:
        rec = Recording(**kwargs)
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    # ── Read ─────────────────────────────────────────────────────────────────

    def get(self, recording_id: str) -> Optional[Recording]:
        return self.db.get(Recording, recording_id)

    def get_or_404(self, recording_id: str) -> Recording:
        from fastapi import HTTPException
        rec = self.get(recording_id)
        if rec is None:
            raise HTTPException(404, f"Recording '{recording_id}' not found.")
        return rec

    def list(
        self,
        organization_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        canonical_label: Optional[str] = None,
        processing_status: Optional[str] = None,
        upload_mode: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Recording], int]:
        q = self.db.query(Recording)
        if organization_id:
            q = q.filter(Recording.organization_id == organization_id)
        if dataset_id:
            q = q.filter(Recording.dataset_id == dataset_id)
        if canonical_label:
            q = q.filter(Recording.canonical_label == canonical_label)
        if processing_status:
            q = q.filter(Recording.processing_status == processing_status)
        if upload_mode:
            q = q.filter(Recording.upload_mode == upload_mode)
        total = q.count()
        items = q.order_by(Recording.created_at.desc()).offset(offset).limit(limit).all()
        return items, total

    # ── Update ───────────────────────────────────────────────────────────────

    def update_status(self, recording_id: str, status: str, **extra) -> Optional[Recording]:
        rec = self.get(recording_id)
        if rec is None:
            return None
        rec.processing_status = status
        for k, v in extra.items():
            setattr(rec, k, v)
        rec.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def update(self, recording_id: str, **kwargs) -> Optional[Recording]:
        rec = self.get(recording_id)
        if rec is None:
            return None
        for k, v in kwargs.items():
            setattr(rec, k, v)
        rec.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    # ── Quality Reports ───────────────────────────────────────────────────────

    def save_quality_report(self, recording_id: str, **kwargs) -> RecordingQualityReport:
        rpt = RecordingQualityReport(recording_id=recording_id, **kwargs)
        self.db.add(rpt)
        self.db.commit()
        self.db.refresh(rpt)
        return rpt

    def get_quality_report(self, recording_id: str) -> Optional[RecordingQualityReport]:
        return (
            self.db.query(RecordingQualityReport)
            .filter(RecordingQualityReport.recording_id == recording_id)
            .order_by(RecordingQualityReport.created_at.desc())
            .first()
        )

    # ── Features ─────────────────────────────────────────────────────────────

    def save_features(self, recording_id: str, **kwargs) -> SignalFeatures:
        sf = SignalFeatures(recording_id=recording_id, **kwargs)
        self.db.add(sf)
        self.db.commit()
        self.db.refresh(sf)
        return sf

    def get_features(self, recording_id: str) -> Optional[SignalFeatures]:
        return (
            self.db.query(SignalFeatures)
            .filter(SignalFeatures.recording_id == recording_id)
            .order_by(SignalFeatures.created_at.desc())
            .first()
        )

    # ── Stats ─────────────────────────────────────────────────────────────────

    def label_distribution(self, organization_id: Optional[str] = None) -> dict:
        q = self.db.query(Recording.canonical_label, func.count(Recording.id))
        if organization_id:
            q = q.filter(Recording.organization_id == organization_id)
        rows = q.group_by(Recording.canonical_label).all()
        return {label or "unknown": count for label, count in rows}

    def processing_status_counts(self, organization_id: Optional[str] = None) -> dict:
        q = self.db.query(Recording.processing_status, func.count(Recording.id))
        if organization_id:
            q = q.filter(Recording.organization_id == organization_id)
        rows = q.group_by(Recording.processing_status).all()
        return {status: count for status, count in rows}
