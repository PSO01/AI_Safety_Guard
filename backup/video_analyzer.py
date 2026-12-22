
import os
import cv2
import subprocess
from collections import Counter, deque
from ultralytics import YOLO
import torch

import detector.safety_analyzer as sa


# 프로젝트 기본 경로
BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

# 모델 경로
PERSON_MODEL_PATH = os.path.join(
    BASE_DIR, "models", "yolo11s.pt"
)

HELMET_MODEL_PATH = os.path.join(
    BASE_DIR, "models", "best_helmet.pt"
)

VEST_MODEL_PATH = os.path.join(
    BASE_DIR,
    "runs",
    "detect",
    "vest_yolo11n",
    "weights",
    "best.pt"
)

# ByteTrack 설정
TRACKER_CONFIG = os.path.join(
    BASE_DIR, "detector", "bytetrack_custom.yaml"
)

# 출력 폴더
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


# 안전 상태별 색상 (BGR)
STATUS_COLORS = {
    "NORMAL": (0, 200, 0),
    "WARNING": (0, 165, 255),
    "DANGER": (0, 0, 255),
    "UNCERTAIN": (255, 0, 255)
}

# GPU 설정: CUDA 사용 가능하면 RTX GPU + FP16 추론
INFERENCE_DEVICE = 0 if torch.cuda.is_available() else "cpu"
USE_HALF = torch.cuda.is_available()

# 모델 초기화 함수
def load_models():

    person_model = YOLO(PERSON_MODEL_PATH)
    helmet_model = YOLO(HELMET_MODEL_PATH)
    vest_model = YOLO(VEST_MODEL_PATH)

    return person_model, helmet_model, vest_model

# 탐지 결과 추출 함수
def extract_result_boxes(result):

    boxes_list = []

    if result.boxes is None:
        return boxes_list

    for box in result.boxes:

        coords = tuple(
            box.xyxy[0].cpu().numpy().tolist()
        )

        cls_id = int(box.cls[0].item())
        conf = float(box.conf[0].item())

        boxes_list.append(
            (coords, cls_id, conf)
        )

    return boxes_list

# 최종 통합 분석 함수
def analyze_video_frame(
    frame,
    person_model,
    helmet_model,
    vest_model
):

    # 1. 사람 탐지 및 ByteTrack 추적
    person_result = person_model.track(
        source=frame,
        persist=True,
        tracker=TRACKER_CONFIG,
        classes=[0],
        conf=0.10,
        imgsz=640,
        device=INFERENCE_DEVICE,
        half=USE_HALF,
        verbose=False
    )[0]

    person_boxes = []
    worker_ids = []

    if (
        person_result.boxes is not None
        and person_result.boxes.id is not None
    ):

        tracked_ids = (
            person_result.boxes.id
            .cpu()
            .numpy()
            .astype(int)
        )

        for box, track_id in zip(
            person_result.boxes,
            tracked_ids
        ):

            coords = tuple(
                box.xyxy[0].cpu().numpy().tolist()
            )

            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())

            person_boxes.append(
                (coords, cls_id, conf)
            )

            worker_ids.append(int(track_id))

    # 2. 안전모 탐지
    helmet_result = helmet_model.predict(
        source=frame,
        conf=0.25,
        imgsz=640,
        device=INFERENCE_DEVICE,
        half=USE_HALF,
        verbose=False
    )[0]

    helmet_boxes = extract_result_boxes(
        helmet_result
    )

    # 3. 안전조끼 탐지
    vest_result = vest_model.predict(
        source=frame,
        conf=0.25,
        imgsz=640,
        device=INFERENCE_DEVICE,
        half=USE_HALF,
        verbose=False
    )[0]

    vest_boxes = extract_result_boxes(
        vest_result
    )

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

    # 5. 개인별 안전 상태 판정
    people = []

    for i, (person_box, _, person_conf) in enumerate(
        person_boxes
    ):

        helmet_assignment = helmet_assignments.get(i, [])
        vest_assignment = vest_assignments.get(i, [])

        safety_result = sa.analyze_assigned_safety(
            helmet_assignment,
            vest_assignment,
            helmet_model.names,
            vest_model.names
        )

        people.append({
            "worker_id": worker_ids[i],
            "bbox": person_box,
            "confidence": person_conf,
            "helmet": safety_result["helmet"],
            "vest": safety_result["vest"],
            "status": safety_result["status"]
        })

    return {
        "people": people,
        "person_boxes": person_boxes,
        "helmet_boxes": helmet_boxes,
        "vest_boxes": vest_boxes
    }

# 결과 프레임 시각화 함수
def render_safety_frame(frame, analysis):

    output = frame.copy()

    people = analysis["people"]

    status_counts = Counter(
        person["status"] for person in people
    )

    for person in people:

        worker_id = person["worker_id"]
        x1, y1, x2, y2 = map(int, person["bbox"])

        helmet = person["helmet"]
        vest = person["vest"]
        status = person["status"]

        color = STATUS_COLORS.get(
            status,
            (255, 255, 255)
        )

        # 작업자 바운딩 박스
        cv2.rectangle(
            output,
            (x1, y1),
            (x2, y2),
            color,
            2
        )

        # 작업자 상태
        label = f"Worker {worker_id}: {status}"

        cv2.putText(
            output,
            label,
            (x1, max(y1 - 10, 25)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            2
        )

        # 보호구 착용 상태
        detail = f"H:{helmet} V:{vest}"

        detail_y = min(
            y2 + 20,
            output.shape[0] - 10
        )

        cv2.putText(
            output,
            detail,
            (x1, detail_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            color,
            1
        )

    # 전체 현황
    summary = (
        f"People: {len(people)} | "
        f"Normal: {status_counts['NORMAL']} | "
        f"Warning: {status_counts['WARNING']} | "
        f"Danger: {status_counts['DANGER']} | "
        f"Uncertain: {status_counts['UNCERTAIN']}"
    )

    cv2.rectangle(
        output,
        (0, 0),
        (output.shape[1], 35),
        (30, 30, 30),
        -1
    )

    cv2.putText(
        output,
        summary,
        (10, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        1
    )

    return output


def get_majority_status(status_list, min_valid=3):
    """
    UNKNOWN은 제외하고 유효한 착용 판정만 다수결한다.
    유효한 관측 횟수가 부족하면 UNKNOWN을 반환한다.
    동률이면 가장 최근에 관측된 상태를 선택한다.
    """
    valid_statuses = [
        status for status in status_list
        if status in ("WORN", "NOT_WORN")
    ]

    if len(valid_statuses) < min_valid:
        return "UNKNOWN"

    counts = Counter(valid_statuses)
    max_count = max(counts.values())

    candidates = {
        status for status, count in counts.items()
        if count == max_count
    }

    for status in reversed(valid_statuses):
        if status in candidates:
            return status

    return "UNKNOWN"


def determine_final_status(helmet, vest):
    """
    누적된 안전모와 안전조끼 상태로 최종 안전 상태를 결정한다.
    """
    if helmet == "NOT_WORN" and vest == "NOT_WORN":
        return "DANGER"

    elif helmet == "NOT_WORN" or vest == "NOT_WORN":
        return "WARNING"

    elif helmet == "WORN" and vest == "WORN":
        return "NORMAL"

    return "UNCERTAIN"


def stabilize_worker_states(
    people,
    worker_state_history,
    window_size=5,
    min_valid=3
):
    """
    작업자별 최근 5회 PPE 관측 결과를 이용해
    일시적인 오탐과 미탐을 완화한다.
    """

    for person in people:

        worker_id = int(person["worker_id"])

        # 작업자별 상태 저장 공간 생성
        if worker_id not in worker_state_history:
            worker_state_history[worker_id] = {
                "helmet": deque(maxlen=window_size),
                "vest": deque(maxlen=window_size)
            }

        worker_history = worker_state_history[worker_id]

        # 안전모 및 안전조끼 각각 판정
        for equipment in ("helmet", "vest"):

            current_status = person.get(
                equipment, "UNKNOWN"
            )

            # UNKNOWN도 기록하되 다수결에서는 제외
            worker_history[equipment].append(
                current_status
            )

            valid_statuses = [
                status
                for status in worker_history[equipment]
                if status in ("WORN", "NOT_WORN")
            ]

            # 유효 관측 부족
            if len(valid_statuses) < min_valid:
                person[equipment] = "UNKNOWN"
                continue

            counts = Counter(valid_statuses)
            max_count = max(counts.values())

            candidates = {
                status
                for status, count in counts.items()
                if count == max_count
            }

            # 동률이면 최근 관측 상태 우선
            stable_status = next(
                status
                for status in reversed(valid_statuses)
                if status in candidates
            )

            person[equipment] = stable_status

        # 안정화된 PPE 상태로 최종 판정
        person["status"] = determine_final_status(
            person["helmet"],
            person["vest"]
        )

    return people


def aggregate_worker_statistics(video_history):
    """
    전체 프레임 기록을 Worker ID 기준으로 통합한다.

    - UNKNOWN은 착용/미착용 다수결에서 제외
    - 보호구별 유효 관측 횟수가 3회 미만이면 UNKNOWN
    - Worker ID별 착용 횟수와 착용률 계산
    """

    worker_data = {}

    for frame_data in video_history:
        frame_index = frame_data["frame"]

        for person in frame_data["people"]:
            worker_id = int(person["worker_id"])

            if worker_id not in worker_data:
                worker_data[worker_id] = {
                    "worker_id": worker_id,
                    "helmet_history": [],
                    "vest_history": [],
                    "detection_count": 0,
                    "last_frame": frame_index
                }

            worker = worker_data[worker_id]

            worker["helmet_history"].append(
                person.get("helmet", "UNKNOWN")
            )

            worker["vest_history"].append(
                person.get("vest", "UNKNOWN")
            )

            worker["detection_count"] += 1
            worker["last_frame"] = frame_index

    workers = []

    for worker_id, worker in worker_data.items():

        helmet_history = worker["helmet_history"]
        vest_history = worker["vest_history"]

        # 유효한 보호구 판정만 추출
        helmet_counts = Counter(
            s for s in helmet_history
            if s in ("WORN", "NOT_WORN")
        )

        vest_counts = Counter(
            s for s in vest_history
            if s in ("WORN", "NOT_WORN")
        )

        # 보호구별 다수결
        helmet = get_majority_status(
            helmet_history,
            min_valid=3
        )

        vest = get_majority_status(
            vest_history,
            min_valid=3
        )

        final_status = determine_final_status(
            helmet,
            vest
        )

        # 유효 관측 횟수
        helmet_valid = sum(helmet_counts.values())
        vest_valid = sum(vest_counts.values())

        # 착용률 계산
        helmet_worn_rate = (
            helmet_counts["WORN"] / helmet_valid * 100
            if helmet_valid > 0 else 0
        )

        vest_worn_rate = (
            vest_counts["WORN"] / vest_valid * 100
            if vest_valid > 0 else 0
        )

        workers.append({
            "worker_id": worker_id,

            "helmet": helmet,
            "vest": vest,
            "status": final_status,

            "detection_count": worker["detection_count"],
            "last_frame": worker["last_frame"],

            "helmet_worn_count": helmet_counts["WORN"],
            "helmet_not_worn_count": helmet_counts["NOT_WORN"],
            "helmet_valid_count": helmet_valid,
            "helmet_worn_rate": round(helmet_worn_rate, 1),

            "vest_worn_count": vest_counts["WORN"],
            "vest_not_worn_count": vest_counts["NOT_WORN"],
            "vest_valid_count": vest_valid,
            "vest_worn_rate": round(vest_worn_rate, 1)
        })

    # Worker ID 순서로 정렬
    workers.sort(key=lambda x: x["worker_id"])

    # 최종 작업자별 안전 상태 집계
    status_counts = Counter(
        worker["status"] for worker in workers
    )

    return {
        "total_workers": len(workers),

        "status_counts": {
            "NORMAL": status_counts["NORMAL"],
            "WARNING": status_counts["WARNING"],
            "DANGER": status_counts["DANGER"],
            "UNCERTAIN": status_counts["UNCERTAIN"]
        },

        "workers": workers
    }


# 동영상 전체 분석 함수
def analyze_video(input_path, output_path=None):

    if not os.path.isfile(input_path):
        raise FileNotFoundError(
            f"입력 동영상이 없습니다: {input_path}"
        )

    # 결과 파일 경로
    if output_path is None:

        filename = os.path.splitext(
            os.path.basename(input_path)
        )[0]

        output_path = os.path.join(
            OUTPUT_DIR,
            f"{filename}_result.mp4"
        )

    os.makedirs(
        os.path.dirname(os.path.abspath(output_path)),
        exist_ok=True
    )

    # 모델 로드
    person_model, helmet_model, vest_model = load_models()

    # 동영상 열기
    cap = cv2.VideoCapture(input_path)

    if not cap.isOpened():
        raise RuntimeError("동영상을 열 수 없습니다.")

    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if fps <= 0:
        fps = 24.0

    # 결과 동영상 생성
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    writer = cv2.VideoWriter(
        output_path,
        fourcc,
        fps,
        (width, height)
    )

    if not writer.isOpened():
        cap.release()
        raise RuntimeError("결과 동영상 저장기를 열 수 없습니다.")

    # 분석 통계
    frame_status_counts = Counter()
    video_history = []

    frame_index = 0

    # 작업자별 최근 PPE 판정 기록
    worker_state_history = {}

    try:

        while True:

            ret, frame = cap.read()

            if not ret:
                break

            # 프레임 분석
            analysis = analyze_video_frame(
                frame,
                person_model,
                helmet_model,
                vest_model
            )

            # 안정화 전 원본 판정 기록
            raw_people = [
                {
                    **person,
                    "raw_helmet": person["helmet"],
                    "raw_vest": person["vest"],
                    "raw_status": person["status"]
                }
                for person in analysis["people"]
            ]

            # 화면 표시용 상태 안정화 (프레임당 한 번만 적용)
            analysis["people"] = stabilize_worker_states(
                analysis["people"],
                worker_state_history
            )

            # 프레임 시각화
            result_frame = render_safety_frame(
                frame,
                analysis
            )

            writer.write(result_frame)

            # 프레임별 상태 집계
            for person in analysis["people"]:

                frame_status_counts[
                    person["status"]
                ] += 1

            # ID 및 안전 상태 기록
            video_history.append({
                "frame": frame_index,
                "people": raw_people
            })

            frame_index += 1

            if frame_index % 30 == 0:

                progress = (
                    frame_index / max(frame_count, 1)
                ) * 100

                print(
                    f"분석 진행: {frame_index}/{frame_count} "
                    f"({progress:.1f}%)"
                )

    finally:

        cap.release()
        writer.release()

    # Worker ID 기준 통계 계산
    worker_summary = aggregate_worker_statistics(
        video_history
    )

    summary = {
        "processed_frames": frame_index,

        # 프레임별 탐지 횟수
        "total_detections": sum(frame_status_counts.values()),

        # 프레임별 상태 판정 횟수
        "frame_status_counts": dict(frame_status_counts),

        # 고유 작업자 기준 통계
        "worker_summary": worker_summary,

        "output_path": output_path
    }

    return summary, video_history