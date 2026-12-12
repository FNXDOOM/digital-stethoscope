"""Incident and alert management endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import User
from services.api.repositories.incidents_repo import IncidentRepository
from services.core.security import get_current_user, get_optional_user

router = APIRouter(prefix="/api/v1", tags=["incidents"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class IncidentCreate(BaseModel):
    organization_id: str
    title: str
    description: Optional[str] = None
    category: str  # suspected_leakage|acoustic_anomaly|sensor_fault|device_offline|...
    priority: str = "medium"
    related_recording_id: Optional[str] = None
    related_device_id: Optional[str] = None


class IncidentUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[str] = None
    resolution_notes: Optional[str] = None
    is_physically_confirmed: Optional[bool] = None


class IncidentOut(BaseModel):
    id: str
    organization_id: str
    title: str
    description: Optional[str] = None
    category: str
    status: str
    priority: str
    assigned_to: Optional[str] = None
    is_physically_confirmed: bool
    resolution_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlertOut(BaseModel):
    id: str
    organization_id: str
    alert_rule: str
    severity: str
    title: str
    message: Optional[str] = None
    is_acknowledged: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Incidents ─────────────────────────────────────────────────────────────────

@router.post("/incidents", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    body: IncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = IncidentRepository(db)
    inc = repo.create_incident(**body.model_dump())
    return IncidentOut.model_validate(inc)


@router.get("/incidents")
def list_incidents(
    organization_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    repo = IncidentRepository(db)
    items, total = repo.list_incidents(
        organization_id=organization_id,
        status=status, category=category,
        limit=limit, offset=offset,
    )
    return {
        "items": [IncidentOut.model_validate(i) for i in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.get("/incidents/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    repo = IncidentRepository(db)
    inc = repo.get_incident(incident_id)
    if inc is None:
        raise HTTPException(404, "Incident not found.")
    return IncidentOut.model_validate(inc)


@router.patch("/incidents/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: str,
    body: IncidentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = IncidentRepository(db)
    inc = repo.update_incident(incident_id, **{k: v for k, v in body.model_dump().items() if v is not None})
    if inc is None:
        raise HTTPException(404, "Incident not found.")
    return IncidentOut.model_validate(inc)


# ── Alerts ────────────────────────────────────────────────────────────────────

@router.get("/alerts")
def list_alerts(
    organization_id: Optional[str] = Query(default=None),
    is_acknowledged: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    repo = IncidentRepository(db)
    items, total = repo.list_alerts(
        organization_id=organization_id,
        is_acknowledged=is_acknowledged,
        limit=limit, offset=offset,
    )
    return {
        "items": [AlertOut.model_validate(a) for a in items],
        "total": total, "limit": limit, "offset": offset,
    }


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = IncidentRepository(db)
    alert = repo.acknowledge_alert(alert_id, current_user.id)
    if alert is None:
        raise HTTPException(404, "Alert not found.")
    return AlertOut.model_validate(alert)


# ── Notifications ─────────────────────────────────────────────────────────────

@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = IncidentRepository(db)
    items = repo.list_notifications(current_user.id, unread_only=unread_only)
    return {"items": items, "total": len(items)}


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = IncidentRepository(db)
    n = repo.mark_read(notification_id, current_user.id)
    if n is None:
        raise HTTPException(404, "Notification not found.")
    return {"id": n.id, "is_read": n.is_read}
