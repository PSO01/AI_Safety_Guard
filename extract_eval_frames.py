
import cv2
import os

# 원본 동영상
VIDEO_PATH = "test_videos/construction_test.mp4"

# 평가 이미지 저장 경로
SAVE_DIR = "evaluation/images/val"

os.makedirs(SAVE_DIR, exist_ok=True)

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("동영상을 열 수 없습니다.")

total_frames = int(
    cap.get(cv2.CAP_PROP_FRAME_COUNT)
)

# 약 20~25개 프레임 추출
FRAME_INTERVAL = 9

saved_count = 0

for frame_idx in range(0, total_frames, FRAME_INTERVAL):

    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)

    ret, frame = cap.read()

    if not ret:
        continue

    filename = f"frame_{frame_idx:04d}.jpg"

    save_path = os.path.join(
        SAVE_DIR,
        filename
    )

    cv2.imwrite(save_path, frame)

    saved_count += 1

cap.release()

print("전체 동영상 프레임:", total_frames)
print("추출 이미지:", saved_count)
print("저장 위치:", SAVE_DIR)
