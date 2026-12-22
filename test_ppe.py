
from ultralytics import YOLO

# 통합 PPE 모델
model = YOLO("runs/detect/ppe_unified/weights/best.pt")

# 클래스 이름 확인
print("클래스:", model.names)

# 테스트 영상 탐지
results = model.predict(
    source="test_videos/Example of Hi-Definition Video Surveillance of a Factory Floor - by CCTVDOC.COM.mp4",
    conf=0.25,
    imgsz=640,
    save=True,
    device=0
)

print("영상 탐지 완료!")
