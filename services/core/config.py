"""Application configuration loaded from environment variables / .env file."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Supabase ──────────────────────────────────────────────────────────────
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_anon_key: str = ""

    # ── PostgreSQL ────────────────────────────────────────────────────────────
    database_url: str = ""
    database_url_async: str = ""

    # ── JWT ───────────────────────────────────────────────────────────────────
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # ── Storage buckets ───────────────────────────────────────────────────────
    storage_bucket_recordings: str = "recordings"
    storage_bucket_processed: str = "processed-signals"
    storage_bucket_models: str = "model-artifacts"
    storage_bucket_reports: str = "research-reports"
    signed_url_expiry_seconds: int = 3600

    # ── API ───────────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_env: str = "development"
    cors_origins: str = "http://localhost:3000"
    max_upload_mb: int = 50

    # ── Qdrant ────────────────────────────────────────────────────────────────
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection_features: str = "acoustic_features_v1"

    # ── Redis ─────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── MQTT ──────────────────────────────────────────────────────────────────
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_use_tls: bool = False
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_client_id: str = "ds2-backend-001"
    mqtt_topic_prefix: str = "digital-stethoscope"
    mqtt_qos: int = 1

    # ── App ───────────────────────────────────────────────────────────────────
    app_name: str = "Digital Stethoscope 2.0"
    app_version: str = "2.0.0"
    log_level: str = "INFO"
    seed: int = 42

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.api_env.lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
