
import cv2
from ultralytics import YOLO

import detector.safety_analyzer as sa


# 모델 경로
VEST_MODEL_PATH = (
    "runs/detect/vest_yolo11n/weights/best.pt"
)

VIDEO_PATH = "test_videos/Workers_at_construction_site_6f3f8b62.mp4"

# 모델 로드
vest_model = YOLO(VEST_MODEL_PATH)

print("클래스:", vest_model.names)

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("영상을 열 수 없습니다.")

frame_index = 0

while True:

    ret, frame = cap.read()

    if not ret:
        break

    # 새 조끼 모델 탐지
    result = vest_model.predict(
        source=frame,
        conf=0.25,
        imgsz=640,
        verbose=False
    )[0]

    vest_boxes = []

    if result.boxes is not None:
        for box in result.boxes:

            coords = tuple(
                box.xyxy[0].cpu().numpy().tolist()
            )

            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())

            vest_boxes.append(
                (coords, cls_id, conf)
            )

            class_name = vest_model.names[cls_id]

            print(
                f"Frame {frame_index} | "
                f"{class_name} | "
                f"Confidence: {conf:.3f}"
            )

    # 임시 사람 영역
    # 실제 시스템에서는 ByteTrack의 person_boxes 사용
    person_boxes = []

    # YOLO 결과 시각화
    annotated = result.plot()

    cv2.imshow("Vest Integration Test", annotated)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

    frame_index += 1

cap.release()
cv2.destroyAllWindows()

print("테스트 완료")
