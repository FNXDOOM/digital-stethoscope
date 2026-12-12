"""Incident + Alert + AnomalyEvent repository."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from database.models import Alert, AnomalyEvent, Incident, Notification


class IncidentRepository:

    def __init__(self, db: Session):
        self.db = db

    # ── Incidents ────────────────────────────────────────────────────────────

    def create_incident(self, **kwargs) -> Incident:
        inc = Incident(**kwargs)
        self.db.add(inc)
        self.db.commit()
        self.db.refresh(inc)
        return inc

    def get_incident(self, incident_id: str) -> Optional[Incident]:
        return self.db.get(Incident, incident_id)

    def list_incidents(
        self,
        organization_id: Optional[str] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Incident], int]:
        q = self.db.query(Incident)
        if organization_id:
            q = q.filter(Incident.organization_id == organization_id)
        if status:
            q = q.filter(Incident.status == status)
        if category:
            q = q.filter(Incident.category == category)
        total = q.count()
        items = q.order_by(Incident.created_at.desc()).offset(offset).limit(limit).all()
        return items, total

    def update_incident(self, incident_id: str, **kwargs) -> Optional[Incident]:
        inc = self.get_incident(incident_id)
        if inc is None:
            return None
        for k, v in kwargs.items():
            setattr(inc, k, v)
        inc.updated_at = datetime.now(timezone.utc)
        if kwargs.get("status") in ("resolved", "dismissed"):
            inc.resolved_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(inc)
        return inc

    def incident_counts_by_status(self, organization_id: Optional[str] = None) -> dict:
        q = self.db.query(Incident.status, func.count(Incident.id))
        if organization_id:
            q = q.filter(Incident.organization_id == organization_id)
        rows = q.group_by(Incident.status).all()
        return {s: c for s, c in rows}

    # ── Anomaly Events ────────────────────────────────────────────────────────

    def create_anomaly(self, **kwargs) -> AnomalyEvent:
        ev = AnomalyEvent(**kwargs)
        self.db.add(ev)
        self.db.commit()
        self.db.refresh(ev)
        return ev

    def list_anomalies(
        self,
        organization_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[AnomalyEvent], int]:
        q = self.db.query(AnomalyEvent)
        if organization_id:
            q = q.filter(AnomalyEvent.organization_id == organization_id)
        total = q.count()
        items = q.order_by(AnomalyEvent.detected_at.desc()).offset(offset).limit(limit).all()
        return items, total

    # ── Alerts ────────────────────────────────────────────────────────────────

    def create_alert(self, **kwargs) -> Alert:
        alert = Alert(**kwargs)
        self.db.add(alert)
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def get_alert(self, alert_id: str) -> Optional[Alert]:
        return self.db.get(Alert, alert_id)

    def list_alerts(
        self,
        organization_id: Optional[str] = None,
        is_acknowledged: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Alert], int]:
        q = self.db.query(Alert)
        if organization_id:
            q = q.filter(Alert.organization_id == organization_id)
        if is_acknowledged is not None:
            q = q.filter(Alert.is_acknowledged == is_acknowledged)
        total = q.count()
        items = q.order_by(Alert.created_at.desc()).offset(offset).limit(limit).all()
        return items, total

    def acknowledge_alert(self, alert_id: str, user_id: str) -> Optional[Alert]:
        alert = self.get_alert(alert_id)
        if alert is None:
            return None
        alert.is_acknowledged = True
        alert.acknowledged_by = user_id
        alert.acknowledged_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def dedup_check(self, dedup_key: str) -> bool:
        """Return True if an active (non-acknowledged) alert with this key exists."""
        from sqlalchemy import and_
        return (
            self.db.query(Alert)
            .filter(
                and_(
                    Alert.dedup_key == dedup_key,
                    Alert.is_acknowledged == False,
                )
            )
            .first()
        ) is not None

    # ── Notifications ─────────────────────────────────────────────────────────

    def create_notification(self, **kwargs) -> Notification:
        n = Notification(**kwargs)
        self.db.add(n)
        self.db.commit()
        self.db.refresh(n)
        return n

    def list_notifications(self, user_id: str, unread_only: bool = False) -> List[Notification]:
        q = self.db.query(Notification).filter(Notification.user_id == user_id)
        if unread_only:
            q = q.filter(Notification.is_read == False)
        return q.order_by(Notification.created_at.desc()).limit(100).all()

    def mark_read(self, notification_id: str, user_id: str) -> Optional[Notification]:
        n = self.db.get(Notification, notification_id)
        if n and n.user_id == user_id:
            n.is_read = True
            n.read_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(n)
        return n
