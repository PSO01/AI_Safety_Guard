
import os
import csv
import torch

from pathlib import Path
from ultralytics import YOLO


# =====================================
# 1. 기본 경로 설정
# =====================================

BASE_DIR = Path(__file__).resolve().parent

MODEL_DIR = BASE_DIR / "models"
EVAL_DIR = BASE_DIR / "evaluation"

DATA_YAML = EVAL_DIR / "data.yaml"

IMAGE_DIR = EVAL_DIR / "images" / "val"
LABEL_DIR = EVAL_DIR / "labels" / "val"

OUTPUT_DIR = EVAL_DIR / "results"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =====================================
# 2. 모델 경로 설정
# =====================================

MODEL_PATHS = {
    "YOLO11n": MODEL_DIR / "yolo11n.pt",
    "YOLO11s": MODEL_DIR / "yolo11s.pt",
    "YOLO11m": MODEL_DIR / "yolo11m.pt"
}


# =====================================
# 3. 평가 설정
# =====================================

IMGSZ = 960
DEVICE = 0 if torch.cuda.is_available() else "cpu"

print("프로젝트 경로:", BASE_DIR)
print("사용 장치:", DEVICE)


# =====================================
# 4. 파일 존재 여부 확인
# =====================================

required_paths = [
    DATA_YAML,
    IMAGE_DIR,
    LABEL_DIR
]

for path in required_paths:
    if not path.exists():
        raise FileNotFoundError(
            f"필요한 경로가 없습니다: {path}"
        )

for model_name, model_path in MODEL_PATHS.items():
    if not model_path.is_file():
        raise FileNotFoundError(
            f"{model_name} 모델이 없습니다: {model_path}"
        )


# =====================================
# 5. 이미지와 라벨 확인
# =====================================

image_extensions = {".jpg", ".jpeg", ".png"}

images = [
    p for p in IMAGE_DIR.iterdir()
    if p.suffix.lower() in image_extensions
]

labels = list(LABEL_DIR.glob("*.txt"))

image_stems = {p.stem for p in images}
label_stems = {p.stem for p in labels}

missing_labels = image_stems - label_stems
extra_labels = label_stems - image_stems

print("\n===== 평가 데이터 확인 =====")
print("이미지 수:", len(images))
print("라벨 수:", len(labels))
print("라벨 누락 이미지:", len(missing_labels))
print("이미지 없는 라벨:", len(extra_labels))

if not images:
    raise RuntimeError("평가 이미지가 없습니다.")

if missing_labels or extra_labels:
    raise RuntimeError(
        "이미지와 라벨 파일명이 일치하지 않습니다."
    )


# =====================================
# 6. 모델별 평가
# =====================================

results_list = []

for model_name, model_path in MODEL_PATHS.items():

    print("\n" + "=" * 45)
    print(f"{model_name} 평가 시작")
    print("=" * 45)

    model = YOLO(str(model_path))

    metrics = model.val(
        data=str(DATA_YAML),
        split="val",
        imgsz=IMGSZ,
        batch=8,
        classes=[0],
        conf=0.001,
        iou=0.6,
        device=DEVICE,
        workers=0,
        plots=True,
        verbose=False,
        project=str(OUTPUT_DIR),
        name=model_name,
        exist_ok=True
    )

    box_metrics = metrics.box

    precision = float(box_metrics.mp)
    recall = float(box_metrics.mr)
    map50 = float(box_metrics.map50)
    map5095 = float(box_metrics.map)

    inference_ms = float(
        metrics.speed["inference"]
    )

    result = {
        "Model": model_name,
        "Precision": precision,
        "Recall": recall,
        "mAP50": map50,
        "mAP50-95": map5095,
        "Inference_ms": inference_ms
    }

    results_list.append(result)

    print(f"Precision : {precision:.4f}")
    print(f"Recall    : {recall:.4f}")
    print(f"mAP50     : {map50:.4f}")
    print(f"mAP50-95  : {map5095:.4f}")
    print(f"Inference : {inference_ms:.2f} ms")


# =====================================
# 7. 결과 CSV 저장
# =====================================

csv_path = OUTPUT_DIR / "person_model_comparison.csv"

with open(
    csv_path,
    "w",
    newline="",
    encoding="utf-8-sig"
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=results_list[0].keys()
    )

    writer.writeheader()
    writer.writerows(results_list)


# =====================================
# 8. 최종 결과 출력
# =====================================

print("\n" + "=" * 60)
print("최종 모델 성능 비교")
print("=" * 60)

for result in results_list:

    print(
        f"{result['Model']:10} | "
        f"P: {result['Precision']:.4f} | "
        f"R: {result['Recall']:.4f} | "
        f"mAP50: {result['mAP50']:.4f} | "
        f"mAP50-95: {result['mAP50-95']:.4f} | "
        f"Speed: {result['Inference_ms']:.2f} ms"
    )

print("\n결과 CSV:", csv_path)
print("모든 모델 평가 완료!")
