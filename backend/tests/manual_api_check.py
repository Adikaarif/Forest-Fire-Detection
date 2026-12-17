"""Manual integration check: model nyata + event + settings lewat HTTP."""

import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
API = "http://127.0.0.1:8000/api/v1"
IMAGE = ROOT / "test_images" / "smokefire_test_1138.jpg"

with httpx.Client(timeout=120) as client:
    deadline = time.time() + 180
    while time.time() < deadline:
        try:
            health = client.get(f"{API}/health")
        except httpx.TransportError:
            time.sleep(2)
            continue
        if health.status_code == 200:
            break
        time.sleep(2)
    else:
        sys.exit(f"model tidak siap: {health.status_code} {health.text}")

    print("health:", health.json())

    for attempt in range(3):
        started = time.perf_counter()
        response = client.post(
            f"{API}/detections/frame",
            files={"file": ("smokefire_test_1138.jpg", IMAGE.read_bytes(), "image/jpeg")},
            params={"source": "image_test"},
        )
        total_ms = (time.perf_counter() - started) * 1000
        print(f"attempt {attempt + 1}: http={response.status_code} wall_ms={total_ms:.0f}")
        body = response.json()
        print("  inference_ms:", body["inference_ms"], "image:", body["image"])
        for det in body["detections"]:
            print("  detection:", det["class_name"], det["confidence"], det["bbox"])

    events = client.get(f"{API}/events", params={"limit": 5})
    print("events:", events.status_code)
    for event in events.json()["events"]:
        print(
            "  ",
            event["id"],
            event["class_name"],
            "count=", event["detection_count"],
            "max=", event["max_confidence"],
            event["review_status"],
            event["source"],
        )

    first = events.json()["events"][0]["id"]
    patched = client.patch(f"{API}/events/{first}", json={"review_status": "false_positive"})
    print("patch:", patched.status_code, patched.json()["review_status"])

    print("settings:", client.get(f"{API}/settings").json())
    print("settings update:", client.put(f"{API}/settings", json={"confidence_threshold": 0.4}).json())
    print("settings restore:", client.put(f"{API}/settings", json={"confidence_threshold": 0.25}).json())
    print("metrics:", client.get(f"{API}/metrics").json())
