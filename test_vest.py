from ultralytics import YOLO

# 새 안전조끼 모델
model = YOLO(
    "runs/detect/vest_yolo11n/weights/best.pt"
)

print("클래스:", model.names)

# 테스트 영상
results = model.predict(
    source="test_videos/Workers_at_construction_site_6f3f8b62.mp4",
    conf=0.25,
    imgsz=640,
    save=True,
    device=0
)

print("안전조끼 탐지 완료!")
