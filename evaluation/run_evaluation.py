"""Compare the same model with and without class-aware NMS on dataset v2.

Run from the project root:

    .\\.venv\\Scripts\\python.exe evaluation\\run_evaluation.py
    .\\.venv\\Scripts\\python.exe evaluation\\run_evaluation.py --force   # re-run inference

Stage 1 caches raw predictions (confidence >= FLOOR) for the validation and test
splits, so metrics can be recomputed without running inference again.
Stage 2 picks the confidence threshold on the validation split, then evaluates the
test split once with one-to-one matching at IoU 0.50.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import supervision as sv
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.services.inference_service import NMS_IOU

DATASET = Path(os.environ.get("EVAL_DATASET", ROOT / "Dataset.v2i.yolo26"))
EVAL_DIR = ROOT / "evaluation"
RAW_DIR = EVAL_DIR / "raw"
OUTPUT = EVAL_DIR / "current_metrics.json"

CLASS_NAMES = {0: "fire", 1: "smoke"}
# Simpan prediksi hingga ambang terendah yang diuji.
FLOOR = 0.05
IOU_THRESHOLD = 0.50
MAX_SIDE = 640  # sama dengan MAX_FRAME_WIDTH aplikasi
THRESHOLDS = [round(0.05 + 0.05 * i, 2) for i in range(18)]  # 0.05 .. 0.90


def load_env() -> tuple[str, str]:
    load_dotenv(ROOT / ".env")
    model_id = os.getenv("ROBOFLOW_MODEL_ID", "").strip()
    api_key = os.getenv("ROBOFLOW_API_KEY", "").strip()
    if not model_id or not api_key:
        sys.exit("ROBOFLOW_MODEL_ID / ROBOFLOW_API_KEY belum diatur di .env")
    return model_id, api_key


def read_ground_truth(label_path: Path, width: int, height: int) -> np.ndarray:
    """YOLO label (cx cy w h, normalized) -> xyxy pixel. Return (n, 5): x1 y1 x2 y2 class."""
    rows = []
    if label_path.exists():
        for line in label_path.read_text().strip().splitlines():
            parts = line.split()
            if len(parts) != 5:
                raise ValueError(f"Format label YOLO tidak sesuai: {label_path}")
            class_id = int(parts[0])
            cx, cy, bw, bh = (float(value) for value in parts[1:])
            if class_id not in CLASS_NAMES or not (0 <= cx <= 1 and 0 <= cy <= 1 and 0 < bw <= 1 and 0 < bh <= 1):
                raise ValueError(f"Kelas atau koordinat tidak valid: {label_path}")
            rows.append(
                [
                    (cx - bw / 2) * width,
                    (cy - bh / 2) * height,
                    (cx + bw / 2) * width,
                    (cy + bh / 2) * height,
                    class_id,
                ]
            )
    return np.array(rows, dtype=np.float32).reshape(-1, 5)


def predict_split(model, split: str) -> dict:
    images_dir = DATASET / split / "images"
    labels_dir = DATASET / split / "labels"
    records = []
    if not labels_dir.is_dir() or not any(images_dir.glob("*.jpg")):
        sys.exit(f"Dataset {split} tidak ditemukan di {DATASET}. Periksa EVAL_DATASET.")

    for index, image_path in enumerate(sorted(images_dir.glob("*.jpg")), start=1):
        image = cv2.imread(str(image_path))
        if image is None:
            sys.exit(f"Gambar tidak terbaca: {image_path}")

        height, width = image.shape[:2]
        scale = min(1.0, MAX_SIDE / max(height, width))
        if scale < 1.0:
            image = cv2.resize(
                image,
                (round(width * scale), round(height * scale)),
                interpolation=cv2.INTER_AREA,
            )
        resized_h, resized_w = image.shape[:2]

        label = labels_dir / f"{image_path.stem}.txt"
        if not label.is_file():
            sys.exit(f"Label tidak ditemukan: {label}")
        ground_truth = read_ground_truth(label, width, height)
        # Skala GT ke ruang gambar yang dikirim ke model.
        if scale < 1.0 and len(ground_truth):
            ground_truth[:, :4] *= scale

        predictions = model(image, confidence=FLOOR)[0].to_supervision()

        records.append(
            {
                "image": image_path.name,
                "width": int(resized_w),
                "height": int(resized_h),
                "gt": ground_truth.round(3).tolist(),
                "pred": [
                    [round(float(v), 3) for v in box]
                    + [int(cls), round(float(conf), 4)]
                    for box, cls, conf in zip(
                        predictions.xyxy, predictions.class_id, predictions.confidence
                    )
                ],
            }
        )
        if index % 50 == 0:
            print(f"  {split}: {index} gambar diproses", flush=True)

    return {
        "split": split,
        "model_id": None,
        "floor_confidence": FLOOR,
        "max_side": MAX_SIDE,
        "records": records,
    }


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=np.float32)
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    union = area_a[:, None] + area_b[None, :] - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        iou = np.where(union > 0, inter / union, 0.0)
    return iou.astype(np.float32)


def match_image(gt: np.ndarray, pred: np.ndarray, confidence: float, iou_threshold: float):
    """One-to-one greedy matching per class, highest confidence first.

    Returns (tp, fp, fn) per class id, plus confusion counters:
    cross[gt_class][pred_class] for predictions matched to another class' box.
    """
    pred = pred[pred[:, 5] >= confidence] if len(pred) else pred
    pred = pred[np.argsort(-pred[:, 5])] if len(pred) else pred

    tp = {0: 0, 1: 0}
    fp = {0: 0, 1: 0}
    fn = {0: 0, 1: 0}
    cross = {0: {0: 0, 1: 0}, 1: {0: 0, 1: 0}}

    gt_boxes = gt[:, :4] if len(gt) else np.zeros((0, 4), dtype=np.float32)
    gt_classes = gt[:, 4].astype(int) if len(gt) else np.zeros(0, dtype=int)
    matched_gt = np.zeros(len(gt), dtype=bool)

    for row in pred:
        pred_box = row[None, :4]
        pred_class = int(row[4])
        ious = iou_matrix(pred_box, gt_boxes)[0]
        candidates = np.where((~matched_gt) & (ious >= iou_threshold))[0]

        same_class = [i for i in candidates if gt_classes[i] == pred_class]
        if same_class:
            best = max(same_class, key=lambda i: ious[i])
            matched_gt[best] = True
            tp[pred_class] += 1
            continue

        other_class = [i for i in candidates if gt_classes[i] != pred_class]
        if other_class:
            best = max(other_class, key=lambda i: ious[i])
            # Prediksi salah kelas tetap dihitung FP untuk kelas prediksi;
            # GT-nya juga tetap FN untuk kelas sebenarnya.
            cross[int(gt_classes[best])][pred_class] += 1
        fp[pred_class] += 1

    for index, class_id in enumerate(gt_classes):
        if not matched_gt[index]:
            fn[int(class_id)] += 1

    return tp, fp, fn, cross


def counts_to_metrics(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    if precision is None or recall is None or precision + recall == 0:
        f1 = None
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": None if precision is None else round(precision, 4),
        "recall": None if recall is None else round(recall, 4),
        "f1": None if f1 is None else round(f1, 4),
    }


def evaluate(records: list[dict], confidence: float) -> dict:
    totals = {0: {"tp": 0, "fp": 0, "fn": 0}, 1: {"tp": 0, "fp": 0, "fn": 0}}
    cross = {0: {0: 0, 1: 0}, 1: {0: 0, 1: 0}}

    for record in records:
        gt = np.array(record["gt"], dtype=np.float32).reshape(-1, 5)
        pred = np.array(record["pred"], dtype=np.float32).reshape(-1, 6)
        tp, fp, fn, image_cross = match_image(gt, pred, confidence, IOU_THRESHOLD)
        for class_id in (0, 1):
            totals[class_id]["tp"] += tp[class_id]
            totals[class_id]["fp"] += fp[class_id]
            totals[class_id]["fn"] += fn[class_id]
        for gt_class in (0, 1):
            for pred_class in (0, 1):
                cross[gt_class][pred_class] += image_cross[gt_class][pred_class]

    per_class = {
        CLASS_NAMES[class_id]: counts_to_metrics(**totals[class_id])
        for class_id in (0, 1)
    }

    def macro(key: str) -> float | None:
        values = [per_class[name][key] for name in per_class]
        if any(value is None for value in values):
            return None
        return round(sum(values) / len(values), 4)

    total_tp = sum(totals[c]["tp"] for c in (0, 1))
    total_fp = sum(totals[c]["fp"] for c in (0, 1))
    total_fn = sum(totals[c]["fn"] for c in (0, 1))
    micro = counts_to_metrics(total_tp, total_fp, total_fn)

    # Confusion matrix mengikuti tata letak Roboflow:
    # baris = ground truth (fire, smoke, False Pos.), kolom = prediksi (fire, smoke).
    matrix = [
        [per_class["fire"]["tp"], cross[0][1]],
        [cross[1][0], per_class["smoke"]["tp"]],
        [per_class["fire"]["fp"] - cross[1][0], per_class["smoke"]["fp"] - cross[0][1]],
    ]

    return {
        "per_class": per_class,
        "macro": {
            "precision": macro("precision"),
            "recall": macro("recall"),
            "f1": macro("f1"),
        },
        "micro": micro,
        "confusion_matrix": {
            "rows": ["fire", "smoke", "False Pos."],
            "cols": ["fire", "smoke"],
            "matrix": matrix,
            "false_negative": {
                "fire": per_class["fire"]["fn"],
                "smoke": per_class["smoke"]["fn"],
            },
        },
        "totals": totals,
    }


def cross_check_with_supervision(records: list[dict], confidence: float) -> dict:
    """Hitung ulang metrik dengan library supervision sebagai pembanding independen."""
    predictions, targets = [], []
    for record in records:
        pred = np.array(record["pred"], dtype=np.float32).reshape(-1, 6)
        gt = np.array(record["gt"], dtype=np.float32).reshape(-1, 5)
        pred = pred[pred[:, 5] >= confidence] if len(pred) else pred
        predictions.append(
            sv.Detections(
                xyxy=pred[:, :4] if len(pred) else np.zeros((0, 4), dtype=np.float32),
                class_id=(pred[:, 4].astype(int) if len(pred) else np.zeros(0, dtype=int)),
                confidence=(pred[:, 5] if len(pred) else np.zeros(0, dtype=np.float32)),
            )
        )
        targets.append(
            sv.Detections(
                xyxy=gt[:, :4] if len(gt) else np.zeros((0, 4), dtype=np.float32),
                class_id=(gt[:, 4].astype(int) if len(gt) else np.zeros(0, dtype=int)),
            )
        )

    results = {
        "precision": sv.metrics.Precision().update(predictions, targets).compute(),
        "recall": sv.metrics.Recall().update(predictions, targets).compute(),
        "f1": sv.metrics.F1Score().update(predictions, targets).compute(),
    }

    return {
        "library": "supervision",
        "version": sv.__version__,
        "iou_threshold": IOU_THRESHOLD,
        **{
            name: {
                "per_class": {
                    class_name: _per_class_at(result, f"{name}_per_class", class_id)
                    for class_id, class_name in CLASS_NAMES.items()
                },
                "macro": _macro_at(result, f"{name}_per_class"),
            }
            for name, result in results.items()
        },
    }


def _per_class_at(result, field: str, class_id: int) -> float | None:
    """Ambil skor kelas pada IoU 0.50 dari hasil metrik supervision."""
    matrix = getattr(result, field, None)
    if matrix is None:
        return None
    matched = list(result.matched_classes)
    if class_id not in matched:
        return None
    row = matched.index(class_id)
    thresholds = np.asarray(result.iou_thresholds)
    column = int(np.argmin(np.abs(thresholds - IOU_THRESHOLD)))
    return round(float(np.asarray(matrix)[row, column]), 4)


def _macro_at(result, field: str) -> float | None:
    matrix = np.asarray(getattr(result, field, None))
    if matrix.size == 0:
        return None
    thresholds = np.asarray(result.iou_thresholds)
    column = int(np.argmin(np.abs(thresholds - IOU_THRESHOLD)))
    return round(float(matrix[:, column].mean()), 4)


def load_records(path: Path, split: str, model_id: str) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("model_id") != model_id or data.get("split") != split
            or data.get("max_side") != MAX_SIDE or data.get("floor_confidence") != FLOOR
            or not data.get("records")):
        sys.exit(f"Cache prediksi tidak cocok: {path.name}. Jalankan ulang dengan --force.")
    return data["records"]


def suppress_duplicates(records: list[dict]) -> list[dict]:
    filtered = []
    for record in records:
        pred = np.array(record["pred"], dtype=np.float32).reshape(-1, 6)
        boxes = sv.Detections(xyxy=pred[:, :4], class_id=pred[:, 4].astype(int), confidence=pred[:, 5])
        kept = boxes.with_nms(threshold=NMS_IOU, class_agnostic=False)
        rows = np.column_stack((kept.xyxy, kept.class_id, kept.confidence))
        filtered.append({**record, "pred": rows.tolist()})
    return filtered


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="jalankan ulang inference")
    args = parser.parse_args()

    model_id, api_key = load_env()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    raw_files = {split: RAW_DIR / f"current_{split}.json" for split in ("valid", "test")}
    if args.force or not all(path.exists() for path in raw_files.values()):
        from inference_models import AutoModel

        print("Memuat model (ONNX CPU)...")
        started = time.perf_counter()
        model = AutoModel.from_pretrained(
            model_id,
            api_key=api_key,
            backend="onnx",
            onnx_execution_providers=["CPUExecutionProvider"],
        )
        print(f"Model siap dalam {time.perf_counter() - started:.1f} detik")

        if list(model.class_names) != list(CLASS_NAMES.values()):
            sys.exit("Urutan kelas model tidak cocok dengan label.")
        for split, path in raw_files.items():
            print(f"Inference split {split}...")
            payload = predict_split(model, split)
            payload["model_id"] = model_id
            path.write_text(json.dumps(payload), encoding="utf-8")
            print(f"  disimpan: {path.relative_to(ROOT)}")
    else:
        print("Memakai cache prediksi (pakai --force untuk inference ulang)")

    valid = suppress_duplicates(load_records(raw_files["valid"], "valid", model_id))

    sweep = []
    for threshold in THRESHOLDS:
        result = evaluate(valid, threshold)
        sweep.append(
            {
                "threshold": threshold,
                "macro_f1": result["macro"]["f1"],
                "macro_precision": result["macro"]["precision"],
                "macro_recall": result["macro"]["recall"],
            }
        )

    usable = [row for row in sweep if row["macro_f1"] is not None]
    if not usable:
        sys.exit("Tidak ada threshold yang menghasilkan prediksi; cek model.")
    best = max(usable, key=lambda row: (row["macro_f1"], -row["threshold"]))
    confidence = best["threshold"]
    print(f"Threshold terpilih dari validasi: {confidence} (macro F1 {best['macro_f1']})")

    raw_test = load_records(raw_files["test"], "test", model_id)
    test = suppress_duplicates(raw_test)
    result = evaluate(test, confidence)
    check = cross_check_with_supervision(test, confidence)

    gt_counts = {"fire": 0, "smoke": 0}
    for record in test:
        for row in record["gt"]:
            gt_counts[CLASS_NAMES[int(row[4])]] += 1

    payload = {
        "method": {
            "description": (
                "Pembanding lokal pada dataset v2. Keterpisahan dari data latih model aktif belum diverifikasi."
            ),
            "confidence_threshold": confidence,
            "nms_iou": NMS_IOU,
            "confidence_source": (
                "Dipilih dari split validation dengan memaksimalkan macro F1 pada IoU 0.50; "
                "threshold yang sama dipakai sekali pada test split."
            ),
            "iou_threshold": IOU_THRESHOLD,
            "matching": (
                "One-to-one greedy per kelas, prediksi diurutkan confidence menurun, "
                "IoU >= 0.50. Tiap GT hanya boleh dipasangkan sekali."
            ),
            "preprocessing": (
                f"Sisi terpanjang gambar dibatasi {MAX_SIDE} px (sama dengan MAX_FRAME_WIDTH "
                "aplikasi), aspect ratio dipertahankan. Model dipanggil dengan confidence "
                f"floor {FLOOR} agar threshold tidak dibatasi filter bawaan model."
            ),
            "formulas": {
                "precision": "TP / (TP + FP)",
                "recall": "TP / (TP + FN)",
                "f1": "2 * Precision * Recall / (Precision + Recall)",
                "macro": "rata-rata tidak berbobot nilai per kelas",
                "micro": "TP/FP/FN dijumlahkan seluruh kelas lebih dulu",
            },
        },
        "before_nms": evaluate(raw_test, confidence),
        "model": {
            "name": "YOLO26 Nano",
            "model_id": model_id,
            "runtime": "Roboflow Inference Models / ONNX CPU",
        },
        "dataset": {
            "name": "Dataset.v2i.yolo26",
            "version": "2",
            "split": "test",
            "images": len(test),
            "ground_truth_boxes": gt_counts,
        },
        "evaluator": {
            "library": "supervision",
            "version": sv.__version__,
            "cross_check": check,
        },
        "per_class": result["per_class"],
        "macro": result["macro"],
        "micro": result["micro"],
        "confusion_matrix": result["confusion_matrix"],
        "validation": {
            "split": "valid",
            "images": len(valid),
            "selected_threshold": confidence,
            "sweep": sweep,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "reproduce": "python evaluation/run_evaluation.py",
    }

    OUTPUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\n=== Hasil test split ===")
    for name, values in result["per_class"].items():
        print(
            f"{name}: TP={values['tp']} FP={values['fp']} FN={values['fn']} "
            f"P={values['precision']} R={values['recall']} F1={values['f1']}"
        )
    print("macro:", result["macro"])
    print("micro:", result["micro"])
    print("cross-check supervision:", check["precision"]["per_class"], check["recall"]["per_class"])
    print(f"Disimpan: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
