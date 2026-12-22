import numpy as np
from ultralytics import YOLO


def main():
    model = YOLO("runs/detect/vest_2class/weights/best.pt")

    metrics = model.val(
        data="datasets/construction_safety_vest_2class/data.yaml",
        split="test",
        imgsz=640,
        batch=16,
        workers=0,
        device=0
    )

    print("\n===== 클래스별 평가 =====")

    for i, name in model.names.items():
        precision = float(metrics.box.p[i])
        recall = float(metrics.box.r[i])
        map50 = float(metrics.box.ap50[i])
        map5095 = float(np.mean(metrics.box.ap[i]))

        print(f"\n클래스: {name}")
        print(f"Precision: {precision:.4f}")
        print(f"Recall: {recall:.4f}")
        print(f"mAP50: {map50:.4f}")
        print(f"mAP50-95: {map5095:.4f}")


if __name__ == "__main__":
    main()

from ultralytics import YOLO

model = YOLO("runs/detect/vest_2class/weights/best.pt")

model.predict(
    source="datasets/construction_safety_vest_2class/test/images",
    conf=0.25,
    save=True,
    imgsz=640
)
