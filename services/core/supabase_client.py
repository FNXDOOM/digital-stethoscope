"""Supabase client singleton — Auth + Storage."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

from supabase import create_client, Client

from services.core.config import get_settings

settings = get_settings()


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    """Return the Supabase service-role client (server-side only)."""
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env"
        )
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def get_signed_url(bucket: str, path: str, expires_in: int = 3600) -> Optional[str]:
    """Return a signed download URL for a private storage object."""
    try:
        client = get_supabase()
        response = client.storage.from_(bucket).create_signed_url(path, expires_in)
        return response.get("signedURL") or response.get("signedUrl")
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Signed URL failed: %s", exc)
        return None


def upload_file(bucket: str, path: str, data: bytes, content_type: str = "application/octet-stream") -> bool:
    """Upload bytes to Supabase Storage. Returns True on success."""
    try:
        client = get_supabase()
        client.storage.from_(bucket).upload(
            path, data, file_options={"content-type": content_type, "upsert": "true"}
        )
        return True
    except Exception as exc:
        import logging
        logging.getLogger(__name__).error("Upload failed bucket=%s path=%s: %s", bucket, path, exc)
        return False


def ensure_buckets() -> dict:
    """Create required storage buckets if they don't exist. Returns status dict."""
    settings_ = get_settings()
    buckets = [
        settings_.storage_bucket_recordings,
        settings_.storage_bucket_processed,
        settings_.storage_bucket_models,
        settings_.storage_bucket_reports,
    ]
    client = get_supabase()
    results = {}
    for name in buckets:
        try:
            existing = [b.name for b in client.storage.list_buckets()]
            if name not in existing:
                client.storage.create_bucket(name, options={"public": False})
                results[name] = "created"
            else:
                results[name] = "exists"
        except Exception as exc:
            results[name] = f"error: {exc}"
    return results
