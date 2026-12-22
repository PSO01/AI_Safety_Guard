from ultralytics import YOLO


def main():

    # YOLO11s 사전학습 가중치
    model = YOLO("models/yolo11s.pt")

    results = model.train(
        data="datasets/safety_vest/data.yaml",

        epochs=100,
        imgsz=640,
        batch=16,

        patience=20,
        workers=0,
        device=0,

        project="runs/detect",
        name="vest_yolo11s",

        close_mosaic=10,
        save=True,
        plots=True
    )

    print("YOLO11s 안전조끼 학습 완료!")


if __name__ == "__main__":
    main()
