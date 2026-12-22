import os
import sys
import time
import base64
import cv2
import numpy as np
from collections import Counter

from flask import (
    Flask,
    render_template,
    request,
    jsonify
)


# 프로젝트 경로 (detector 모듈 사용)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)

sys.path.insert(0, PROJECT_DIR)

import detector.safety_analyzer as sa
from detector.video_analyzer import (
    load_models,
    extract_result_boxes,
    render_safety_frame
)


app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "bmp", "webp"}

# 보호구 박스 색상 (BGR)
HELMET_BOX_COLOR = (255, 200, 0)
VEST_BOX_COLOR = (0, 220, 255)


# 서버 시작 시 YOLO 모델 1회 로드
person_model, helmet_model, vest_model = load_models()

# 첫 예측 지연 방지 (워밍업)
dummy_frame = np.zeros((720, 1280, 3), dtype=np.uint8)

for model in (person_model, helmet_model, vest_model):
    model.predict(source=dummy_frame, imgsz=640, verbose=False)

print("AI 모델 로드 완료!")


# -----------------------------------
# 모델 성능 데이터
# - 사람 탐지: evaluation/results/person_model_comparison.csv
# - 안전모 / 안전조끼: 각 데이터셋 test split 평가 결과
# -----------------------------------

MODEL_PERFORMANCE = [
    {
        "name": "사람 탐지",
        "model": "YOLO11s",
        "classes": "person",
        "precision": 0.976,
        "recall": 0.918,
        "map50": 0.952,
        "map5095": 0.774,
        "speed": 7.6
    },
    {
        "name": "안전모 탐지",
        "model": "YOLO11s",
        "classes": "Hardhat / NO-Hardhat",
        "precision": 0.646,
        "recall": 0.675,
        "map50": 0.585,
        "map5095": 0.261,
        "speed": 4.8
    },
    {
        "name": "안전조끼 탐지",
        "model": "YOLO11n",
        "classes": "vest / no-vest",
        "precision": 0.875,
        "recall": 0.853,
        "map50": 0.886,
        "map5095": 0.553,
        "speed": 2.6
    }
]

# 사람 탐지 모델 비교 (n / s / m)
PERSON_COMPARISON = [
    {"model": "YOLO11n", "map50": 0.929, "map5095": 0.686, "recall": 0.861, "speed": 4.1},
    {"model": "YOLO11s", "map50": 0.952, "map5095": 0.774, "recall": 0.918, "speed": 7.6},
    {"model": "YOLO11m", "map50": 0.958, "map5095": 0.798, "recall": 0.910, "speed": 17.8}
]

# 클래스별 mAP50
CLASS_PERFORMANCE = [
    {"name": "person", "map50": 0.952},
    {"name": "Hardhat", "map50": 0.908},
    {"name": "vest", "map50": 0.921},
    {"name": "no-vest", "map50": 0.850},
    {"name": "NO-Hardhat", "map50": 0.261}
]


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


@app.route("/")
def index():
    return render_template(
        "index.html",
        models=MODEL_PERFORMANCE,
        person_comparison=PERSON_COMPARISON,
        class_performance=CLASS_PERFORMANCE
    )


# -----------------------------------
# 1. 이미지 예측
# -----------------------------------

@app.route("/predict", methods=["POST"])
def predict_image():

    if "image" not in request.files:
        return jsonify({
            "success": False,
            "message": "이미지 파일을 선택해 주세요."
        }), 400

    file = request.files["image"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "선택된 파일이 없습니다."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "message": "지원하지 않는 이미지 형식입니다."
        }), 400

    # 사람 탐지 신뢰도 기준
    try:
        person_conf = float(request.form.get("conf", 0.35))
    except ValueError:
        person_conf = 0.35

    person_conf = min(max(person_conf, 0.05), 0.95)

    image_bytes = file.read()

    frame = cv2.imdecode(
        np.frombuffer(image_bytes, dtype=np.uint8),
        cv2.IMREAD_COLOR
    )

    if frame is None:
        return jsonify({
            "success": False,
            "message": "이미지를 읽을 수 없습니다."
        }), 400

    try:

        # 1. 사람 탐지
        start = time.perf_counter()

        person_result = person_model.predict(
            source=frame,
            classes=[0],
            conf=person_conf,
            imgsz=640,
            verbose=False
        )[0]

        person_time = (time.perf_counter() - start) * 1000

        # 2. 안전모 탐지
        start = time.perf_counter()

        helmet_result = helmet_model.predict(
            source=frame,
            conf=0.25,
            imgsz=640,
            verbose=False
        )[0]

        helmet_time = (time.perf_counter() - start) * 1000

        # 3. 안전조끼 탐지
        start = time.perf_counter()

        vest_result = vest_model.predict(
            source=frame,
            conf=0.25,
            imgsz=640,
            verbose=False
        )[0]

        vest_time = (time.perf_counter() - start) * 1000

        person_boxes = extract_result_boxes(person_result)
        helmet_boxes = extract_result_boxes(helmet_result)
        vest_boxes = extract_result_boxes(vest_result)

        # 4. 작업자별 보호구 매칭
        helmet_assignments = sa.assign_unique_equipment(
            person_boxes,
            helmet_boxes,
            "helmet"
        )

        vest_assignments = sa.assign_unique_equipment(
            person_boxes,
            vest_boxes,
            "vest"
        )

        # 5. 작업자별 안전 상태 판정
        people = []

        for i, (person_box, _, person_conf_value) in enumerate(person_boxes):

            helmet_assignment = helmet_assignments.get(i, [])
            vest_assignment = vest_assignments.get(i, [])

            safety_result = sa.analyze_assigned_safety(
                helmet_assignment,
                vest_assignment,
                helmet_model.names,
                vest_model.names
            )

            people.append({
                "worker_id": i + 1,
                "bbox": person_box,
                "confidence": round(person_conf_value, 3),
                "helmet": safety_result["helmet"],
                "helmet_conf": round(helmet_assignment[0]["conf"], 3) if helmet_assignment else None,
                "vest": safety_result["vest"],
                "vest_conf": round(vest_assignment[0]["conf"], 3) if vest_assignment else None,
                "status": safety_result["status"]
            })

        # 6. 결과 이미지 그리기 (보호구 박스 + 작업자 판정)
        output = frame.copy()

        for (x1, y1, x2, y2), _, _ in helmet_boxes:
            cv2.rectangle(output, (int(x1), int(y1)), (int(x2), int(y2)), HELMET_BOX_COLOR, 1)

        for (x1, y1, x2, y2), _, _ in vest_boxes:
            cv2.rectangle(output, (int(x1), int(y1)), (int(x2), int(y2)), VEST_BOX_COLOR, 1)

        output = render_safety_frame(output, {"people": people})

        success, encoded = cv2.imencode(
            ".jpg",
            output,
            [cv2.IMWRITE_JPEG_QUALITY, 90]
        )

        if not success:
            raise RuntimeError("결과 이미지 인코딩 실패")

        result_image = (
            "data:image/jpeg;base64,"
            + base64.b64encode(encoded.tobytes()).decode("utf-8")
        )

        counts = Counter(person["status"] for person in people)

        # 평균 신뢰도
        all_confs = [box[2] for box in person_boxes + helmet_boxes + vest_boxes]
        avg_conf = sum(all_confs) / len(all_confs) if all_confs else 0

        return jsonify({
            "success": True,
            "message": "AI 예측 완료!",
            "image": result_image,
            "width": frame.shape[1],
            "height": frame.shape[0],
            "people": [
                {key: value for key, value in person.items() if key != "bbox"}
                for person in people
            ],
            "status_counts": {
                "NORMAL": counts["NORMAL"],
                "WARNING": counts["WARNING"],
                "DANGER": counts["DANGER"],
                "UNCERTAIN": counts["UNCERTAIN"]
            },
            "detections": {
                "person": len(person_boxes),
                "helmet": len(helmet_boxes),
                "vest": len(vest_boxes)
            },
            "times": {
                "person": round(person_time, 1),
                "helmet": round(helmet_time, 1),
                "vest": round(vest_time, 1),
                "total": round(person_time + helmet_time + vest_time, 1)
            },
            "avg_conf": round(avg_conf, 3)
        })

    except Exception as e:

        app.logger.exception("이미지 예측 실패")

        return jsonify({
            "success": False,
            "message": f"예측 중 오류가 발생했습니다: {str(e)}"
        }), 500


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=8878,
        debug=True,
        use_reloader=False
    )
