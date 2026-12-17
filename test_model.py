
import os
import time
import cv2
import supervision as sv

from inference_models import AutoModel


# =====================================
# 1. Configuration
# =====================================

MODEL_ID = os.getenv("ROBOFLOW_MODEL_ID")
API_KEY = os.getenv("ROBOFLOW_API_KEY")

IMAGE_PATH = "test_images/smokefire_test_1138.jpg"
OUTPUT_PATH = "result.jpg"

if not MODEL_ID or not API_KEY:
    raise RuntimeError(
        "ROBOFLOW_MODEL_ID atau ROBOFLOW_API_KEY belum diatur."
    )


# =====================================
# 2. Load Model on Local CPU
# =====================================

print("Loading YOLO26 model...")

start_load = time.perf_counter()

model = AutoModel.from_pretrained(
    MODEL_ID,
    api_key=API_KEY,
    backend="onnx",
    onnx_execution_providers=["CPUExecutionProvider"]
)

load_time = time.perf_counter() - start_load

print(f"Model loaded in {load_time:.2f} seconds")


# =====================================
# 3. Read Local Image
# =====================================

image = cv2.imread(IMAGE_PATH)

if image is None:
    raise FileNotFoundError(
        f"Image tidak ditemukan: {IMAGE_PATH}"
    )

print("Image loaded:", image.shape)


# =====================================
# 4. Run Inference
# =====================================

start_inference = time.perf_counter()

predictions = model(image)

inference_time = time.perf_counter() - start_inference

detections = predictions[0].to_supervision()


# =====================================
# 5. Draw Bounding Boxes
# =====================================

box_annotator = sv.BoxAnnotator()

label_annotator = sv.LabelAnnotator()

annotated_image = box_annotator.annotate(
    scene=image.copy(),
    detections=detections
)

class_names = {
    0: "fire",
    1: "smoke"
}

labels = [
    f"{class_names.get(int(class_id), str(class_id))} {confidence:.2f}"
    for class_id, confidence in zip(
        detections.class_id,
        detections.confidence
    )
]

annotated_image = label_annotator.annotate(
    scene=annotated_image,
    detections=detections,
    labels=labels
)


# =====================================
# 6. Save Result
# =====================================

cv2.imwrite(OUTPUT_PATH, annotated_image)

print("\n========== INFERENCE RESULT ==========")

print("Detected objects:", len(detections))
print(f"Inference time: {inference_time:.3f} seconds")

for label in labels:
    print("Detection:", label)

print("Saved to:", OUTPUT_PATH)
