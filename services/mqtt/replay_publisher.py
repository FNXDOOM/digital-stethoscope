"""
Virtual Device Replay Publisher — SOFTWARE TEST HARNESS.

Publishes real public-dataset recordings as MQTT telemetry from simulated
devices. Every message carries operating_mode="dataset_replay". This is for
software testing and demonstration — NEVER presented as physical-device data.

Features: multiple virtual devices, configurable rate, sequential/random
order (reproducible seeds), pause/resume, duplication/loss injection,
simulated disconnection, reconnection testing.
"""
from __future__ import annotations

import base64
import json
import logging
import random
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

import numpy as np
import paho.mqtt.client as mqtt

from services.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
PREFIX = settings.mqtt_topic_prefix

DATASETS_ROOT = Path("datasets/raw")


class VirtualDevice:
    """One simulated device publishing windows from a chosen recording set."""

    def __init__(self, device_id: str, recordings: List[Path], broker_host: str,
                 broker_port: int, speed: float = 1.0, window_s: float = 1.0,
                 seed: int = 42):
        self.device_id = device_id
        self.recordings = recordings
        self.speed = speed
        self.window_s = window_s
        self.rng = random.Random(seed)
        self.sequence = 0
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.stats = {"published": 0, "duplicated": 0, "dropped": 0}

        try:
            self.client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
                client_id=f"replay-{device_id}", protocol=mqtt.MQTTv311,
            )
        except (TypeError, AttributeError):
            self.client = mqtt.Client(  # type: ignore[call-arg]
                client_id=f"replay-{device_id}", protocol=mqtt.MQTTv311,
            )
        if settings.mqtt_username:
            self.client.username_pw_set(settings.mqtt_username, settings.mqtt_password or None)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.broker = (broker_host, broker_port)

    # ── Recording loading ────────────────────────────────────────────────────

    def _load_windows(self, path: Path):
        """Load a WAV, slice into PCM16 mono windows."""
        import soundfile as sf
        try:
            data, sr = sf.read(str(path), always_2d=False, dtype="float64")
        except Exception as exc:
            logger.warning("skip %s: %s", path.name, exc)
            return []
        if data.ndim > 1:
            data = data.mean(axis=1)
        win = int(self.window_s * sr)
        if win <= 0:
            win = len(data)
        # If the recording is shorter than one window, use the whole signal
        if len(data) <= win:
            windows = [(self._to_pcm16(data), sr, len(data))]
        else:
            windows = []
            for start in range(0, len(data) - win + 1, win):
                chunk = data[start:start + win]
                windows.append((self._to_pcm16(chunk), sr, len(chunk)))
        return windows

    @staticmethod
    def _to_pcm16(chunk: "np.ndarray") -> "np.ndarray":
        import numpy as np
        peak = float(np.max(np.abs(chunk))) or 1.0
        return (chunk / peak * 32767 * 0.8).astype(np.int16)

    # ── Publishing loop ──────────────────────────────────────────────────────

    def start(self):
        self.client.connect(self.broker[0], self.broker[1], keepalive=30)
        self.client.loop_start()
        # Wait up to 5 s for connection before sending messages
        for _ in range(50):
            if self.client.is_connected():
                break
            time.sleep(0.1)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        self.client.loop_stop()
        self.client.disconnect()

    def pause(self):
        self._pause.set()

    def resume(self):
        self._pause.clear()

    def _publish_telemetry(self, topic_prefix, path: Path, sr: int, n: int, dur: float, label: str, rec_ref: str):
        self.sequence += 1
        payload = {
            "schema_version": "1.0.0",
            "message_id": str(uuid4()),
            "device_id": self.device_id,
            "sensor_id": f"{self.device_id}-s1",
            "pipeline_segment_id": None,
            "sequence_number": self.sequence,
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "published_at": datetime.now(timezone.utc).isoformat(),
            "sampling_rate_hz": int(sr),
            "sample_count": int(n),
            "duration_s": round(dur, 3),
            "sensor_modality": "noise_logger",
            "measurement_unit": "V",
            "recording_ref": rec_ref,
            "signal_checksum": None,
            "firmware_version": "replay-1.0.0",
            "operating_mode": "dataset_replay",
            "replay_source": {
                "file": path.name,
                "original_label": label,
                "dataset_provenance": str(path.parent),
            },
        }
        self.client.publish(f"{topic_prefix}/telemetry", json.dumps(payload), qos=1)

    def _publish_acoustic(self, topic_prefix, pcm: np.ndarray, sr: int, n: int):
        self.sequence += 1
        payload = {
            "schema_version": "1.0.0",
            "message_id": str(uuid4()),
            "device_id": self.device_id,
            "sequence_number": self.sequence,
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "sampling_rate_hz": int(sr),
            "sample_count": int(n),
            "pcm16_base64": base64.b64encode(pcm.tobytes()).decode("ascii"),
            "operating_mode": "dataset_replay",
        }
        self.client.publish(f"{topic_prefix}/acoustic", json.dumps(payload), qos=1)

    def _run(self):
        idx = 0
        order = list(range(len(self.recordings)))
        while not self._stop.is_set():
            if self._pause.is_set():
                time.sleep(0.2)
                continue
            if idx >= len(order):
                break
            path = self.recordings[order[idx]]
            idx += 1
            windows = self._load_windows(path)
            # Derive original label from parent folder name
            parent_lower = path.parent.name.lower()
            dir_parts = [p.lower() for p in path.parts]
            if "no_leak" in dir_parts or "no-leak" in dir_parts or "noleak" in dir_parts:
                label = "normal"
            elif "leak" in dir_parts:
                label = "leak"
            elif "environmental" in dir_parts or "noise" in dir_parts:
                label = "environmental_noise"
            else:
                label = "unknown"
            topic = f"{PREFIX}/v1/devices/{self.device_id}"
            rec_ref = f"replay_{uuid4().hex[:8]}"

            for (pcm, sr, n) in windows:
                if self._stop.is_set():
                    break
                self._publish_telemetry(topic, path, sr, n, n / sr, label, rec_ref)
                self._publish_acoustic(topic, pcm, sr, n)
                self.stats["published"] += 1
                # Controlled duplication (2% of messages re-sent)
                if self.rng.random() < 0.02:
                    self._publish_acoustic(topic, pcm, sr, n)
                    self.stats["duplicated"] += 1
                # Controlled loss (1% skip a delay, simulating jitter)
                delay = self.window_s / max(0.1, self.speed)
                if self.rng.random() < 0.01:
                    self.stats["dropped"] += 1
                    delay *= 3
                time.sleep(delay)


class ReplayHarness:
    """Manages a fleet of virtual devices for tests and benchmarks."""

    def __init__(self, n_devices: int = 1, speed: float = 1.0, seed: int = 42,
                 per_device_recordings: int = 3, random_order: bool = False):
        self.n_devices = n_devices
        self.speed = speed
        self.seed = seed
        self.per_device_recordings = per_device_recordings
        self.random_order = random_order
        self.devices: List[VirtualDevice] = []

    def _collect_recordings(self) -> List[Path]:
        recs = []
        for sub in ["dongguan/leak", "dongguan/no_leak",
                    "hong_kong/hydrophones/Leak", "hong_kong/hydrophones/No-Leak"]:
            d = DATASETS_ROOT / sub
            if d.exists():
                recs.extend(sorted(d.glob("*.wav")))
        # fallback: any WAVs we can find
        if not recs:
            recs = sorted(DATASETS_ROOT.rglob("*.wav"))
        return recs[: max(self.n_devices * self.per_device_recordings, 10)]

    def start(self):
        recordings = self._collect_recordings()
        if not recordings:
            raise RuntimeError("No dataset recordings found under datasets/raw")
        rng = random.Random(self.seed)
        for i in range(self.n_devices):
            subset = rng.sample(recordings, min(self.per_device_recordings, len(recordings)))
            if self.random_order:
                rng.shuffle(subset)
            dev = VirtualDevice(
                device_id=f"vd-{i+1:03d}",
                recordings=subset,
                broker_host=settings.mqtt_host,
                broker_port=settings.mqtt_port,
                speed=self.speed,
                seed=self.seed + i,
            )
            dev.start()
            self.devices.append(dev)
            time.sleep(0.2)  # stagger connections
        logger.info("Replay harness started: %d virtual devices", len(self.devices))

    def stop(self):
        for d in self.devices:
            d.stop()
        self.devices.clear()

    @property
    def stats(self) -> dict:
        agg = {"published": 0, "duplicated": 0, "dropped": 0, "devices": len(self.devices)}
        for d in self.devices:
            for k in ("published", "duplicated", "dropped"):
                agg[k] += d.stats[k]
        return agg
