
from ultralytics import YOLO


def main():

    # 1. YOLO11n 사전학습 모델
    model = YOLO("models/yolo11n.pt")

    # 2. 안전조끼 2클래스 학습
    results = model.train(
        data="datasets/safety_vest/data.yaml",

        epochs=100,
        imgsz=640,
        batch=16,

        patience=20,
        workers=0,
        device=0,

        project="runs/detect",
        name="vest_yolo11n",

        close_mosaic=10,
        save=True,
        plots=True
    )

    print("안전조끼 모델 학습 완료!")


if __name__ == "__main__":
    main()


