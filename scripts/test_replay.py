"""Quick smoke-test for the replay harness — runs 1 device for 15 seconds."""
import sys, os, time, logging
sys.path.insert(0, ".")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

from services.mqtt.replay_publisher import ReplayHarness

harness = ReplayHarness(n_devices=1, speed=10.0, seed=42, per_device_recordings=2)
print("Collecting recordings...")
recs = harness._collect_recordings()
print(f"Found {len(recs)} recordings: {[r.name[:40] for r in recs[:3]]}")
if not recs:
    print("ERROR: no recordings found")
    sys.exit(1)

print("Starting replay (15 s at 10x speed)...")
harness.start()
time.sleep(15)
stats = harness.stats
harness.stop()
print(f"Stats: {stats}")
print(f"PDR = {stats['published']} messages published, {stats['duplicated']} duplicates, {stats['dropped']} simulated drops")
