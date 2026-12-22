
from ultralytics import YOLO
from pathlib import Path
import shutil

# 모델 저장 폴더
MODEL_DIR = Path("models")
MODEL_DIR.mkdir(exist_ok=True)

# 다운로드할 모델
model_names = [
    "yolo11s.pt",
    "yolo11m.pt"
]

for model_name in model_names:

    print(f"\n{model_name} 다운로드 시작...")

    # Ultralytics가 공식 사전학습 가중치를 다운로드
    model = YOLO(model_name)

    # 다운로드된 가중치 위치 확인
    source_path = Path(model.ckpt_path)

    # models 폴더로 복사
    target_path = MODEL_DIR / model_name

    if source_path.resolve() != target_path.resolve():
        shutil.copy2(source_path, target_path)

    print("저장 완료:", target_path.resolve())

print("\n모든 모델 다운로드 완료!")
