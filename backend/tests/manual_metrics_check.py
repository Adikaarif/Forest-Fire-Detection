import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
API = "http://127.0.0.1:8000/api/v1"

data = json.loads((ROOT / "evaluation" / "model_metrics.json").read_text(encoding="utf-8"))
metrics = data["metrics"]

# F1 yang dilaporkan Roboflow vs F1 hasil hitung dari precision+recall harus berdekatan.
p, r = metrics["precision"], metrics["recall"]
computed = 2 * p * r / (p + r)
print(f"f1 reported={metrics['f1_score']} computed={computed:.4f}")
assert abs(computed - metrics["f1_score"]) < 0.002, "F1 tidak konsisten"

# AP per kelas harus berada di rentang valid dan rata-ratanya dekat dengan mAP@50 keseluruhan.
ap = {name: values["ap50"] for name, values in data["per_class"].items()}
assert all(0 < value <= 1 for value in ap.values()), ap
mean_ap = sum(ap.values()) / len(ap)
print(f"per-class AP@50={ap} mean={mean_ap:.3f} map50={metrics['map50']}")
assert 0.75 < mean_ap < 0.85

# Confusion matrix: total ground truth per kelas harus masuk akal.
counts = data["confusion_matrix"]["counts"]
fire_total = counts["fire"]["true_positive"] + counts["fire"]["false_negative"]
smoke_total = counts["smoke"]["true_positive"] + counts["smoke"]["false_negative"]
print(f"GT fire={fire_total} smoke={smoke_total}")
assert fire_total == 210 and smoke_total == 120

# Setiap artifact yang dirujuk harus ada dan bisa diambil lewat API.
with httpx.Client(timeout=60) as client:
    body = client.get(f"{API}/metrics").json()
    assert body["available"] is True
    for key, name in data["artifacts"].items():
        if not name:
            print(f"{key}: belum tersedia")
            continue
        assert (ROOT / "evaluation" / "artifacts" / name).is_file(), name
        response = client.get(f"{API}/metrics/artifact/{name}")
        print(f"{key}: http={response.status_code} bytes={len(response.content)}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("image/")

print("OK")
