import os

from detector.video_analyzer import analyze_video


BASE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

# 테스트 동영상 경로
INPUT_VIDEO = os.path.join(
    BASE_DIR,
    "test_videos",
    "construction_test.mp4"
)

# 결과 동영상 경로
OUTPUT_VIDEO = os.path.join(
    BASE_DIR,
    "outputs",
    "construction_test_result.mp4"
)


# 동영상 분석 실행
summary, history = analyze_video(
    INPUT_VIDEO,
    OUTPUT_VIDEO
)


print("\n===== 분석 완료 =====")

print("처리 프레임:", summary["processed_frames"])
print("전체 탐지 횟수:", summary["total_detections"])

print("\n===== 안전 상태별 탐지 횟수 =====")

for status, count in summary["status_counts"].items():

    print(f"{status}: {count}")

print("\n결과 파일:", summary["output_path"])

worker_summary = summary["worker_summary"]

print("\n===== 고유 작업자 안전 현황 =====")

print(
    "전체 작업자:",
    worker_summary["total_workers"],
    "명"
)

for status, count in worker_summary["status_counts"].items():

    print(f"{status}: {count}명")


print("\n===== 작업자별 상세 결과 =====")

for worker in worker_summary["workers"]:

    print(
        f"Worker {worker['worker_id']} | "
        f"Helmet: {worker['helmet']} | "
        f"Vest: {worker['vest']} | "
        f"Status: {worker['status']} | "
        f"탐지 프레임: {worker['detection_count']}"
    )