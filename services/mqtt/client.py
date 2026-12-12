"""
MQTT client for Digital Stethoscope 2.0.

- TLS (HiveMQ Cloud) or plaintext (local Mosquitto)
- Auto-reconnect with exponential backoff
- Last Will and Testament for device-death detection
- QoS 1, sequence tracking, application-level deduplication
- Connection health metrics
"""
from __future__ import annotations

import json
import logging
import ssl
import threading
import time
from collections import OrderedDict
from typing import Callable, Dict, Optional

import paho.mqtt.client as mqtt

from services.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

PREFIX = settings.mqtt_topic_prefix


class MqttService:
    """Singleton MQTT service with subscription management and dedup."""

    def __init__(self):
        self._client: Optional[mqtt.Client] = None
        self._connected = threading.Event()
        self._handlers: Dict[str, Callable] = {}
        self._seen: "OrderedDict[str, float]" = OrderedDict()  # message_id -> time
        self._seen_max = 20000
        self._lock = threading.Lock()
        self.stats = {
            "published": 0,
            "received": 0,
            "duplicates": 0,
            "invalid": 0,
            "reconnects": 0,
            "last_connect_s": None,
            "last_disconnect_s": None,
        }

    # ── Connection ──────────────────────────────────────────────────────────

    def connect(self, on_connect_extra: Optional[Callable] = None) -> bool:
        try:
            try:
                client = mqtt.Client(
                    callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
                    client_id=settings.mqtt_client_id,
                    protocol=mqtt.MQTTv311,
                    clean_session=True,
                )
            except (TypeError, AttributeError):
                # paho < 2.0 fallback
                client = mqtt.Client(  # type: ignore[call-arg]
                    client_id=settings.mqtt_client_id,
                    protocol=mqtt.MQTTv311,
                    clean_session=True,
                )
            if settings.mqtt_use_tls:
                client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLS_CLIENT)
            if settings.mqtt_username:
                client.username_pw_set(settings.mqtt_username, settings.mqtt_password or None)

            # LWT: backend announces its own death
            client.will_set(
                topic=f"{PREFIX}/v1/system/backend-status",
                payload=json.dumps({"status": "offline", "client": settings.mqtt_client_id}),
                qos=1, retain=True,
            )
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message

            client.reconnect_delay_set(min_delay=1, max_delay=60)
            client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=30)
            self._client = client  # assign BEFORE loop_start so handlers can use it
            client.loop_start()
            ok = self._connected.wait(timeout=15)
            if ok:
                # Announce alive
                self.publish(
                    f"{PREFIX}/v1/system/backend-status",
                    {"status": "online", "client": settings.mqtt_client_id},
                    retain=True,
                )
                logger.info("MQTT connected to %s:%s", settings.mqtt_host, settings.mqtt_port)
            return bool(ok)
        except Exception as exc:
            logger.warning("MQTT connect failed: %s", exc)
            return False

    def disconnect(self):
        if self._client:
            self._client.disconnect()
            self._client.loop_stop()

    # ── Callbacks ───────────────────────────────────────────────────────────

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self._connected.set()
            self.stats["last_connect_s"] = time.time()
            # (Re)subscribe to all registered topics
            for topic in self._handlers:
                client.subscribe(topic, qos=settings.mqtt_qos)
        else:
            logger.error("MQTT connect refused rc=%s", rc)

    def _on_disconnect(self, client, userdata, rc):
        self._connected.clear()
        self.stats["last_disconnect_s"] = time.time()
        if rc != 0:
            self.stats["reconnects"] += 1
            logger.warning("MQTT unexpected disconnect (rc=%s) — auto-reconnecting", rc)

    def _on_message(self, client, userdata, msg):
        self.stats["received"] += 1
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            self.stats["invalid"] += 1
            return

        # Application-level dedup by message_id
        mid = payload.get("message_id")
        if mid:
            with self._lock:
                if mid in self._seen:
                    self.stats["duplicates"] += 1
                    return
                self._seen[mid] = time.time()
                if len(self._seen) > self._seen_max:
                    # trim oldest half (bounded memory)
                    for _ in range(self._seen_max // 2):
                        self._seen.popitem(last=False)
        # Match topic against handlers (exact, # wildcard, + wildcard)
        def _matches(pattern: str, topic: str) -> bool:
            if pattern == topic:
                return True
            if pattern.endswith("/#"):
                return topic.startswith(pattern[:-2] + "/") or topic == pattern[:-2]
            if "#" in pattern:
                return topic.startswith(pattern.replace("/#", "/").replace("#", ""))
            # + wildcard: match single level
            if "+" in pattern:
                p_parts = pattern.split("/")
                t_parts = topic.split("/")
                if len(p_parts) != len(t_parts):
                    return False
                return all(pp == tp or pp == "+" for pp, tp in zip(p_parts, t_parts))
            return False

        matched = False
        for t, h in self._handlers.items():
            if t == msg.topic or _matches(t, msg.topic):
                try:
                    h(payload, msg.topic)
                    matched = True
                except Exception:
                    logger.exception("handler error topic=%s pattern=%s", msg.topic, t)
                    self.stats["invalid"] += 1
        if not matched:
            logger.debug("No handler for topic=%s (handlers: %s)", msg.topic, list(self._handlers.keys()))

    # ── Public API ──────────────────────────────────────────────────────────

    def subscribe(self, topic_filter: str, handler: Callable):
        self._handlers[topic_filter] = handler
        if self._client and self._connected.is_set():
            self._client.subscribe(topic_filter, qos=settings.mqtt_qos)

    def publish(self, topic: str, payload: dict, qos: Optional[int] = None, retain: bool = False) -> bool:
        if not (self._client and self._connected.is_set()):
            return False
        info = self._client.publish(
            topic, json.dumps(payload),
            qos=qos if qos is not None else settings.mqtt_qos,
            retain=retain,
        )
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            self.stats["published"] += 1
            return True
        return False

    @property
    def connected(self) -> bool:
        return self._connected.is_set()

    def health(self) -> dict:
        return {
            "connected": self.connected,
            "broker": f"{settings.mqtt_host}:{settings.mqtt_port}",
            "tls": settings.mqtt_use_tls,
            **self.stats,
        }


# Singleton
mqtt_service = MqttService()
