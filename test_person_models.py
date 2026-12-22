
import cv2
import torch
import matplotlib.pyplot as plt

from ultralytics import YOLO


# 원본 테스트 동영상 경로
VIDEO_PATH = "test_videos/construction_test.mp4"


# 비교할 모델
models = {
    "YOLO11n": YOLO("yolo11n.pt"),
    "YOLO11s": YOLO("yolo11s.pt"),
    "YOLO11m": YOLO("yolo11m.pt")
}


# 테스트할 프레임
FRAME_INDICES = [0, 24, 48, 72, 96]

# 탐지 설정
CONF = 0.30
IMGSZ = 960
IOU = 0.45


# 동영상에서 프레임 추출
cap = cv2.VideoCapture(VIDEO_PATH)

frames = []

for frame_idx in FRAME_INDICES:

    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)

    ret, frame = cap.read()

    if ret:
        frames.append((frame_idx, frame))

cap.release()


# GPU 사용 여부
device = 0 if torch.cuda.is_available() else "cpu"

print("사용 장치:", device)


# 모델별 탐지 비교
for model_name, model in models.items():

    print(f"\n===== {model_name} =====")

    fig, axes = plt.subplots(
        1,
        len(frames),
        figsize=(22, 5)
    )

    if len(frames) == 1:
        axes = [axes]

    for ax, (frame_idx, frame) in zip(axes, frames):

        result = model.predict(
            source=frame,
            classes=[0],
            conf=CONF,
            iou=IOU,
            imgsz=IMGSZ,
            device=device,
            verbose=False
        )[0]

        detection_count = len(result.boxes)

        print(
            f"Frame {frame_idx}: "
            f"{detection_count}명 탐지"
        )

        annotated = result.plot()

        annotated = cv2.cvtColor(
            annotated,
            cv2.COLOR_BGR2RGB
        )

        ax.imshow(annotated)
        ax.set_title(
            f"Frame {frame_idx} | {detection_count} detections"
        )
        ax.axis("off")

    plt.suptitle(model_name)
    plt.tight_layout()
    plt.show()
