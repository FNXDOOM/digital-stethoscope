"""Authentication endpoints — JWT issuance and Supabase Auth / local user verification."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from jose import jwt
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from database.engine import get_db
from database.models import Organization, OrganizationMember, Role, User
from services.core.config import get_settings
from services.core.security import get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
settings = get_settings()

CREDENTIAL_STORE = Path("configs/.auth_credentials.json")


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if not _EMAIL_RE.match(val):
            raise ValueError("Invalid email address")
        return val


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: Optional[str] = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if not _EMAIL_RE.match(val):
            raise ValueError("Invalid email address")
        return val


def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}:{dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, hash_hex = stored.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000).hex()
        return hmac.compare_digest(expected, hash_hex)
    except Exception:
        return False


def _load_creds() -> dict:
    if CREDENTIAL_STORE.exists():
        try:
            return json.loads(CREDENTIAL_STORE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_creds(data: dict) -> None:
    CREDENTIAL_STORE.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIAL_STORE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _issue_jwt(user: User) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=max(60, settings.access_token_expire_minutes))
    payload = {
        "sub": user.supabase_user_id or user.id,
        "email": user.email,
        "user_metadata": {"full_name": user.display_name or user.email.split("@")[0]},
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _ensure_user_and_membership(db: Session, email: str, display_name: Optional[str] = None,
                                supabase_uid: Optional[str] = None) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        uid = supabase_uid or str(uuid.uuid4())
        user = User(
            supabase_user_id=uid,
            email=email,
            display_name=display_name or email.split("@")[0],
            is_active=True,
        )
        db.add(user)
        db.flush()

        org = db.query(Organization).filter(Organization.slug == "ds2-primary").first()
        if org:
            role = db.query(Role).filter(Role.name == "operator").first()
            db.add(OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role_id=role.id if role else None,
                role_name="operator",
            ))
        db.commit()
        db.refresh(user)
    return user


def _try_supabase_login(email: str, password: str) -> Optional[dict]:
    if not settings.supabase_url or "YOUR_PROJECT_ID" in settings.supabase_url or not settings.supabase_anon_key:
        return None
    try:
        import urllib.request
        url = f"{settings.supabase_url.rstrip('/')}/auth/v1/token?grant_type=password"
        req = urllib.request.Request(
            url,
            data=json.dumps({"email": email, "password": password}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "apikey": settings.supabase_anon_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    return None


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if len(body.password) < 6:
        raise HTTPException(422, "Password must be at least 6 characters.")

    creds = _load_creds()
    if email in creds or db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "An account with this email already exists.")

    uid = str(uuid.uuid4())
    creds[email] = {
        "user_id": uid,
        "password_hash": _hash_password(body.password),
        "display_name": body.display_name or email.split("@")[0],
    }
    _save_creds(creds)

    user = _ensure_user_and_membership(db, email, display_name=body.display_name, supabase_uid=uid)
    token = _issue_jwt(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
        },
    }


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    creds = _load_creds()

    # 1. Check local credential store
    entry = creds.get(email)
    if entry and _verify_password(body.password, entry["password_hash"]):
        user = _ensure_user_and_membership(
            db, email,
            display_name=entry.get("display_name"),
            supabase_uid=entry.get("user_id"),
        )
        if not user.is_active:
            raise HTTPException(403, "Account disabled.")
        return {
            "access_token": _issue_jwt(user),
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "display_name": user.display_name,
            },
        }

    # 2. Try Supabase Auth if user exists in Supabase
    sb = _try_supabase_login(email, body.password)
    if sb and sb.get("access_token"):
        sb_user = sb.get("user") or {}
        user = _ensure_user_and_membership(
            db, email,
            display_name=(sb_user.get("user_metadata") or {}).get("full_name"),
            supabase_uid=sb_user.get("id"),
        )
        return {
            "access_token": sb["access_token"],
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "display_name": user.display_name,
            },
        }

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "display_name": current_user.display_name,
        "is_active": current_user.is_active,
    }
