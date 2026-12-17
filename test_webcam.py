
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

if not MODEL_ID or not API_KEY:
    raise RuntimeError(
        "ROBOFLOW_MODEL_ID atau ROBOFLOW_API_KEY belum diatur."
    )


# =====================================
# 2. Load Model on Local CPU
# =====================================

print("Loading YOLO26 model...")

model = AutoModel.from_pretrained(
    MODEL_ID,
    api_key=API_KEY,
    backend="onnx",
    onnx_execution_providers=["CPUExecutionProvider"]
)

print("Model successfully loaded!")


# =====================================
# 3. Initialize Webcam
# =====================================

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    raise RuntimeError(
        "Webcam tidak dapat dibuka. Periksa izin kamera."
    )

# Mengurangi resolusi untuk meringankan proses
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

print("Webcam started!")
print("Press Q to exit.")


# =====================================
# 4. Initialize Annotators
# =====================================

box_annotator = sv.BoxAnnotator()
label_annotator = sv.LabelAnnotator()

class_names = {
    0: "fire",
    1: "smoke"
}


# =====================================
# 5. Real-time Detection
# =====================================

try:
    while True:

        ret, frame = cap.read()

        if not ret:
            print("Failed to capture frame.")
            break

        start_time = time.perf_counter()

        # Inference menggunakan CPU laptop
        predictions = model(frame)

        inference_time = time.perf_counter() - start_time

        detections = predictions[0].to_supervision()

        # Generate labels
        labels = []

        if (
            detections.class_id is not None
            and detections.confidence is not None
        ):
            for class_id, confidence in zip(
                detections.class_id,
                detections.confidence
            ):
                class_name = class_names.get(
                    int(class_id),
                    str(class_id)
                )

                labels.append(
                    f"{class_name} {confidence:.2f}"
                )

        # Draw bounding boxes
        annotated_frame = box_annotator.annotate(
            scene=frame.copy(),
            detections=detections
        )

        annotated_frame = label_annotator.annotate(
            scene=annotated_frame,
            detections=detections,
            labels=labels
        )

        # Calculate FPS
        fps = (
            1 / inference_time
            if inference_time > 0
            else 0
        )

        # Detection status
        if len(detections) > 0:
            status = "OBJECT DETECTED"
        else:
            status = "NO OBJECT DETECTED"

        cv2.putText(
            annotated_frame,
            status,
            (15, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0) if len(detections) > 0 else (255, 255, 255),
            2
        )

        cv2.putText(
            annotated_frame,
            f"Inference: {inference_time:.3f}s | FPS: {fps:.2f}",
            (15, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            2
        )

        # Show webcam
        cv2.imshow(
            "Forest Fire Detection - Local CPU",
            annotated_frame
        )

        # Press Q to exit
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

finally:
    cap.release()
    cv2.destroyAllWindows()

    print("Webcam stopped.")
