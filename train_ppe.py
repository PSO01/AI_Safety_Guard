
from ultralytics import YOLO


def main():

    # 1. YOLO11s 사전학습 모델
    model = YOLO("models/yolo11s.pt")

    # 2. 5클래스 통합 학습
    results = model.train(
        data="datasets/construction_safety_full/data.yaml",

        epochs=100,
        imgsz=640,
        batch=16,

        patience=20,
        workers=0,
        device=0,

        project="runs/detect",
        name="ppe_unified",

        # 마지막 10 epoch에서 Mosaic 증강 비활성화
        close_mosaic=10,

        # 학습 결과 저장
        save=True,
        plots=True
    )

    print("통합 PPE 모델 학습 완료!")


if __name__ == "__main__":
    main()
