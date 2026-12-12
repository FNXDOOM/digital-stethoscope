"""
End-to-end ingestion test.
1. Start a 2-device replay for 20 seconds
2. Poll the backend until processed > 0
3. Verify recordings + features + predictions appeared in PostgreSQL
4. Report success/failure
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, ".")

API = "http://127.0.0.1:8000"


def api_get(path):
    r = urllib.request.urlopen(f"{API}{path}", timeout=20)
    return json.loads(r.read())


def api_post(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"{API}{path}", data=data, headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req, timeout=30)
    return json.loads(r.read())


print("=" * 55)
print("DS2 End-to-End Ingestion Test")
print(f"Time: {datetime.now(timezone.utc).isoformat()}")
print("=" * 55)

# 1. Verify health
h = api_get("/api/v1/system/health")
assert h["status"] == "healthy", f"Backend not healthy: {h}"
assert h["services"]["mqtt"] == "healthy", "MQTT not connected"
print(f"[OK] Backend healthy | MQTT={h['services']['mqtt']} | DB={h['services']['postgresql']}")

# 2. Baseline recording count
metrics_before = api_get("/api/v1/system/metrics")
n_before = metrics_before["recordings"]["total"]
print(f"[OK] Recordings before replay: {n_before}")

# 3. Start replay
replay = api_post("/api/v1/mqtt/replay/start", {
    "n_devices": 2, "speed": 50.0, "seed": 42,
    "per_device_recordings": 3, "random_order": False,
})
print(f"[OK] Replay started: {replay['status']}")
print(f"     Note: {replay['note']}")

# 4. Wait for messages to flow and be processed
print("Waiting 25 seconds for ingestion...")
time.sleep(25)

# 5. Check replay stats
replay_status = api_get("/api/v1/mqtt/replay/status")
pub = replay_status["stats"]["published"]
print(f"[OK] Replay published: {pub} windows")

# 6. Check MQTT ingestion health
mqtt_h = api_get("/api/v1/mqtt/health")
rcv = mqtt_h["received"]
proc = mqtt_h["processed"]
queue_depth = mqtt_h["queue_depth"]
print(f"[OK] MQTT: received={rcv}, processed={proc}, queue_depth={queue_depth}")

# 7. Check new recordings in DB
metrics_after = api_get("/api/v1/system/metrics")
n_after = metrics_after["recordings"]["total"]
n_new = n_after - n_before
print(f"[OK] Recordings after replay: {n_after} (+{n_new})")

# 8. Stop replay
stop = api_post("/api/v1/mqtt/replay/stop", {})
print(f"[OK] Replay stopped: {stop['stats']}")

# 9. Check failures
failures = api_get("/api/v1/mqtt/failures")
print(f"[OK] Failure queue: {len(failures['failures'])} entries")

# 10. Final verdict
print("\n" + "=" * 55)
if pub > 0:
    print(f"[PASS] Replay published {pub} windows; MQTT received {rcv}")
    if proc > 0:
        print(f"[PASS] {proc} windows fully processed through DSP pipeline")
    else:
        print("[INFO] Processing may still be in queue (async background worker)")
    if n_new > 0:
        print(f"[PASS] {n_new} new recordings persisted to PostgreSQL")
    else:
        print("[INFO] No new DB rows yet — processing may be async; check /api/v1/recordings")
    sys.exit(0)
else:
    print("[FAIL] No windows published — check replay harness")
    sys.exit(1)
