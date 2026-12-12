"""Test paho 2.0 pub/sub on the local broker."""
import sys, json, time, threading
sys.path.insert(0, ".")
import paho.mqtt.client as mqtt

received = []

def on_connect(c, ud, flags, rc):
    print(f"SUB connected rc={rc}")
    if rc == 0:
        c.subscribe("digital-stethoscope/#", qos=1)
        print("SUB subscribed")

def on_msg(c, ud, msg):
    print(f"SUB received: {msg.topic} len={len(msg.payload)}")
    received.append(msg.topic)

try:
    sub = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
                      client_id="test-sub-2")
except Exception:
    sub = mqtt.Client(client_id="test-sub-2")

sub.on_connect = on_connect
sub.on_message = on_msg
sub.connect("localhost", 1883, keepalive=30)
sub.loop_start()
time.sleep(3)

try:
    pub = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
                      client_id="test-pub-2")
except Exception:
    pub = mqtt.Client(client_id="test-pub-2")

pub.connect("localhost", 1883)
pub.loop_start()
time.sleep(1)
info = pub.publish("digital-stethoscope/v1/devices/vd-001/acoustic",
                   json.dumps({"message_id": "test1", "device_id": "vd-001"}), qos=1)
print(f"PUB result rc={info.rc}")
time.sleep(5)
sub.loop_stop()
pub.loop_stop()
print(f"Received {len(received)}: {received}")
sys.exit(0 if received else 1)
