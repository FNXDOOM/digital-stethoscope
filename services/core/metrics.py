"""
Prometheus metrics for Digital Stethoscope 2.0.
Exposed at /metrics — protect this endpoint in production.

Labels are bounded (no recording_id, device_id, etc as label values).
"""
from __future__ import annotations

from prometheus_client import (
    CONTENT_TYPE_LATEST, Counter, Gauge, Histogram,
    generate_latest, REGISTRY,
)

# ── HTTP ─────────────────────────────────────────────────────────────────────
http_requests_total = Counter(
    "ds2_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint_group", "status_code"],
)
http_request_duration_seconds = Histogram(
    "ds2_http_request_duration_seconds",
    "HTTP request duration",
    ["method", "endpoint_group"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0],
)
http_errors_total = Counter(
    "ds2_http_errors_total",
    "Total HTTP errors (4xx/5xx)",
    ["endpoint_group"],
)
active_requests = Gauge("ds2_active_requests", "Active HTTP requests")

# ── Database ─────────────────────────────────────────────────────────────────
db_operation_duration_seconds = Histogram(
    "ds2_db_operation_duration_seconds",
    "Database operation duration",
    ["operation"],
    buckets=[0.001, 0.01, 0.05, 0.1, 0.5, 1.0],
)

# ── MQTT ─────────────────────────────────────────────────────────────────────
mqtt_messages_received_total = Counter(
    "ds2_mqtt_messages_received_total",
    "MQTT messages received",
    ["payload_type"],
)
mqtt_duplicates_total = Counter("ds2_mqtt_duplicates_total", "MQTT duplicate messages")
mqtt_invalid_total = Counter("ds2_mqtt_invalid_total", "MQTT invalid messages")
mqtt_connected = Gauge("ds2_mqtt_connected", "MQTT broker connection status (1=connected)")
mqtt_queue_depth = Gauge("ds2_mqtt_queue_depth", "MQTT ingestion queue depth")

# ── DSP / ML ─────────────────────────────────────────────────────────────────
dsp_processing_duration_seconds = Histogram(
    "ds2_dsp_processing_duration_seconds",
    "DSP feature extraction duration",
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0],
)
ml_inference_duration_seconds = Histogram(
    "ds2_ml_inference_duration_seconds",
    "ML inference duration",
    ["algorithm"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1],
)
recordings_processed_total = Counter(
    "ds2_recordings_processed_total",
    "Recordings processed through DSP pipeline",
    ["status"],
)
processing_failures_total = Counter(
    "ds2_processing_failures_total",
    "Processing pipeline failures",
    ["stage"],
)

# ── WebSocket ─────────────────────────────────────────────────────────────────
websocket_connections_active = Gauge("ds2_websocket_connections_active", "Active WS connections")

# ── Incidents ─────────────────────────────────────────────────────────────────
incidents_created_total = Counter(
    "ds2_incidents_created_total",
    "Incidents created",
    ["category"],
)

# ── Service ──────────────────────────────────────────────────────────────────
service_up = Gauge("ds2_service_up", "Service health (1=up)", ["service"])


def metrics_response():
    """Return raw Prometheus text for /metrics endpoint."""
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
