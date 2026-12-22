import subprocess
import imageio_ffmpeg
import os
import uuid
import json
import cv2
import numpy as np
import threading
import secrets
import time
import requests
from urllib.parse import urlencode
from dotenv import load_dotenv

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    send_from_directory,
    Response,
    redirect
)

from werkzeug.utils import secure_filename

from detector.video_analyzer import (
    analyze_video,
    load_models,
    analyze_video_frame,
    render_safety_frame,
    stabilize_worker_states
)


load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-local-secret")

KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY", "")
KAKAO_CLIENT_SECRET = os.getenv("KAKAO_CLIENT_SECRET", "")
KAKAO_REDIRECT_URI = os.getenv(
    "KAKAO_REDIRECT_URI",
    "http://localhost:5000/kakao/callback"
)
KAKAO_TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kakao_token.json")
kakao_send_lock = threading.Lock()
KAKAO_ALERT_COOLDOWN_SECONDS = 60
kakao_alert_last_sent = {}
kakao_alert_cooldown_lock = threading.Lock()


# 웹캠 실시간 분석 상태
webcam_state = None
webcam_lock = threading.Lock()

# 프로젝트 경로
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "outputs")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

ALLOWED_EXTENSIONS = {"mp4", "avi", "mov", "mkv"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


@app.route("/")
def index():
    return render_template("index.html")


# -----------------------------------
# 1. 동영상 업로드
# -----------------------------------

@app.route("/upload", methods=["POST"])
def upload_video():

    if "video" not in request.files:
        return jsonify({
            "success": False,
            "message": "동영상 파일을 선택해 주세요."
        }), 400

    file = request.files["video"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "선택된 파일이 없습니다."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "message": "지원하지 않는 동영상 형식입니다."
        }), 400

    original_name = secure_filename(file.filename)

    # 파일명 중복 방지
    unique_name = f"{uuid.uuid4().hex}_{original_name}"

    save_path = os.path.join(
        UPLOAD_FOLDER,
        unique_name
    )

    file.save(save_path)

    return jsonify({
        "success": True,
        "message": "동영상 업로드 성공!",
        "filename": unique_name
    })

# -----------------------------------
# H.264 동영상 변환 함수
# -----------------------------------

def convert_to_h264(input_path, output_path):

    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

    command = [
        ffmpeg_path,
        "-y",
        "-i", input_path,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-an",
        output_path
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"H.264 변환 실패:\n{result.stderr[-2000:]}"
        )

    return output_path

# -----------------------------------
# 2. AI 동영상 분석
# -----------------------------------

@app.route("/analyze", methods=["POST"])
def analyze_uploaded_video():

    data = request.get_json(silent=True) or {}

    filename = data.get("filename", "")

    # 업로드된 파일명만 허용
    if not filename or os.path.basename(filename) != filename:
        return jsonify({
            "success": False,
            "message": "올바르지 않은 파일명입니다."
        }), 400

    input_path = os.path.join(
        UPLOAD_FOLDER,
        filename
    )

    if not os.path.isfile(input_path):
        return jsonify({
            "success": False,
            "message": "업로드된 동영상을 찾을 수 없습니다."
        }), 404

    # 결과 파일명
    output_filename = (
        f"{os.path.splitext(filename)[0]}_result.mp4"
    )

    output_path = os.path.join(
        OUTPUT_FOLDER,
        output_filename
    )

    try:

        # AI 분석 실행
        summary, history = analyze_video(
            input_path,
            output_path
        )

        # 브라우저 재생용 H.264 변환
        h264_filename = (
            f"{os.path.splitext(filename)[0]}_result_h264.mp4"
        )

        h264_path = os.path.join(
            OUTPUT_FOLDER,
            h264_filename
        )

        convert_to_h264(
            output_path,
            h264_path
        )

        return jsonify({
            "success": True,
            "message": "AI 안전 분석 완료!",
            "result_video": h264_filename,
            "summary": summary
        })

    except Exception as e:

        app.logger.exception("동영상 분석 실패")

        return jsonify({
            "success": False,
            "message": f"분석 중 오류가 발생했습니다: {str(e)}"
        }), 500


# -----------------------------------
# 3. 분석 결과 동영상 제공
# -----------------------------------

@app.route("/outputs/<path:filename>")
def get_result_video(filename):

    return send_from_directory(
        OUTPUT_FOLDER,
        filename
    )



# -----------------------------------
# KakaoTalk: OAuth 및 나에게 위험 알림
# -----------------------------------

def save_kakao_token(token_data):
    """카카오 토큰을 프로젝트 로컬 파일에 저장한다."""
    current = {}
    if os.path.exists(KAKAO_TOKEN_FILE):
        try:
            with open(KAKAO_TOKEN_FILE, "r", encoding="utf-8") as f:
                current = json.load(f)
        except (OSError, json.JSONDecodeError):
            current = {}

    current.update(token_data)
    current["saved_at"] = time.time()

    temp_path = KAKAO_TOKEN_FILE + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(current, f, ensure_ascii=False, indent=2)
    os.replace(temp_path, KAKAO_TOKEN_FILE)


def load_kakao_token():
    if not os.path.exists(KAKAO_TOKEN_FILE):
        return None
    try:
        with open(KAKAO_TOKEN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def kakao_token_request(data):
    payload = {
        "client_id": KAKAO_REST_API_KEY,
        **data
    }
    if KAKAO_CLIENT_SECRET:
        payload["client_secret"] = KAKAO_CLIENT_SECRET

    response = requests.post(
        "https://kauth.kakao.com/oauth/token",
        data=payload,
        timeout=10
    )
    response.raise_for_status()
    return response.json()


def get_valid_kakao_access_token():
    token = load_kakao_token()
    if not token:
        raise RuntimeError("카카오 연동이 필요합니다. /kakao/login 에서 먼저 로그인해 주세요.")

    expires_at = token.get("saved_at", 0) + token.get("expires_in", 0)
    if time.time() < expires_at - 60:
        return token["access_token"]

    refresh_token = token.get("refresh_token")
    if not refresh_token:
        raise RuntimeError("카카오 토큰이 만료되었습니다. /kakao/login 에서 다시 연동해 주세요.")

    refreshed = kakao_token_request({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token
    })
    # refresh 응답에 refresh_token이 없으면 기존 토큰을 보존한다.
    if "refresh_token" not in refreshed:
        refreshed["refresh_token"] = refresh_token
    save_kakao_token(refreshed)
    return refreshed["access_token"]


def send_kakao_danger_message(worker):
    """실제 카카오톡 '나와의 채팅' 발송."""
    access_token = get_valid_kakao_access_token()

    worker_id = worker.get("worker_id", "Unknown")
    helmet = {"WORN": "착용", "NOT_WORN": "미착용"}.get(
        worker.get("helmet"), "미확인"
    )
    vest = {"WORN": "착용", "NOT_WORN": "미착용"}.get(
        worker.get("vest"), "미확인"
    )

    message_text = (
        "🚨 AI Safety Guard 위험 감지\\n"
        f"작업자: Worker #{worker_id}\\n"
        f"안전모: {helmet}\\n"
        f"안전조끼: {vest}\\n"
        "위험 상태가 감지되었습니다. 현장을 확인해 주세요."
    )

    template_object = {
        "object_type": "text",
        "text": message_text,
        "link": {
            "web_url": "https://developers.kakao.com",
            "mobile_web_url": "https://developers.kakao.com"
        },
        "button_title": "카카오 개발자센터"
    }

    response = requests.post(
        "https://kapi.kakao.com/v2/api/talk/memo/default/send",
        headers={"Authorization": f"Bearer {access_token}"},
        data={
            "template_object": json.dumps(
                template_object, ensure_ascii=False
            )
        },
        timeout=10
    )
    response.raise_for_status()
    result = response.json()
    if result.get("result_code") != 0:
        raise RuntimeError(f"카카오 메시지 발송 실패: {result}")
    app.logger.info("카카오 위험 알림 발송 완료: Worker #%s", worker_id)


def kakao_send_in_background(worker):
    try:
        # API 중복 호출 경합 방지. 실제 쿨다운 판정은 브라우저에서 작업자별로 수행.
        with kakao_send_lock:
            send_kakao_danger_message(worker)
    except Exception:
        app.logger.exception(
            "카카오 위험 알림 발송 실패 (Worker #%s)",
            worker.get("worker_id", "Unknown")
        )


@app.route("/kakao/login")
def kakao_login():
    if not KAKAO_REST_API_KEY:
        return "서버 .env에 KAKAO_REST_API_KEY를 설정해 주세요.", 500

    state = secrets.token_urlsafe(24)
    from flask import session
    session["kakao_oauth_state"] = state

    params = {
        "client_id": KAKAO_REST_API_KEY,
        "redirect_uri": KAKAO_REDIRECT_URI,
        "response_type": "code",
        "scope": "talk_message",
        "state": state
    }
    return redirect(
        "https://kauth.kakao.com/oauth/authorize?" + urlencode(params)
    )


@app.route("/kakao/callback")
def kakao_callback():
    from flask import session

    if request.args.get("error"):
        return f"카카오 로그인 실패: {request.args.get('error_description', request.args.get('error'))}", 400

    returned_state = request.args.get("state")
    expected_state = session.pop("kakao_oauth_state", None)
    if not expected_state or returned_state != expected_state:
        return "OAuth state 검증에 실패했습니다. 다시 /kakao/login을 실행해 주세요.", 400

    code = request.args.get("code")
    if not code:
        return "카카오 인증 코드가 없습니다.", 400

    try:
        token_data = kakao_token_request({
            "grant_type": "authorization_code",
            "redirect_uri": KAKAO_REDIRECT_URI,
            "code": code
        })
        save_kakao_token(token_data)
        return "카카오톡 연동이 완료되었습니다. 이 창을 닫고 AI Safety Guard로 돌아가세요."
    except Exception as e:
        app.logger.exception("카카오 OAuth 토큰 발급 실패")
        return f"카카오 토큰 발급 실패: {e}", 500


@app.route("/kakao/status")
def kakao_status():
    token = load_kakao_token()
    return jsonify({
        "connected": bool(token and token.get("access_token")),
        "login_url": "/kakao/login"
    })


@app.route("/kakao/alert", methods=["POST"])
def kakao_alert():
    data = request.get_json(silent=True) or {}
    worker_id = data.get("worker_id")
    if worker_id is None:
        return jsonify({"success": False, "message": "worker_id가 필요합니다."}), 400

    worker = {
        "worker_id": str(worker_id),
        "helmet": data.get("helmet", "UNKNOWN"),
        "vest": data.get("vest", "UNKNOWN")
    }

    # 서버 측 작업자별 60초 쿨다운: 브라우저/탭이 여러 개여도 중복 발송 방지
    now = time.monotonic()
    with kakao_alert_cooldown_lock:
        last_sent = kakao_alert_last_sent.get(worker["worker_id"])
        if last_sent is not None:
            elapsed = now - last_sent
            remaining = KAKAO_ALERT_COOLDOWN_SECONDS - elapsed
            if remaining > 0:
                return jsonify({
                    "success": False,
                    "cooldown": True,
                    "worker_id": worker["worker_id"],
                    "remaining_seconds": int(remaining + 0.999),
                    "message": "해당 작업자는 60초 쿨다운 중입니다."
                }), 429

        # 발송 요청을 접수하는 시점에 예약하여 동시 요청 중복 방지
        kakao_alert_last_sent[worker["worker_id"]] = now

    # 요청 응답을 먼저 반환하고, Kakao API 호출은 별도 스레드에서 처리한다.
    threading.Thread(
        target=kakao_send_in_background,
        args=(worker,),
        daemon=True
    ).start()

    return jsonify({"success": True, "message": "카카오 알림 발송을 요청했습니다."}), 202


# -----------------------------------
# 4. 실시간 웹캠 분석
# -----------------------------------

@app.route("/webcam/start", methods=["POST"])
def start_webcam():

    global webcam_state

    with webcam_lock:

        if webcam_state is not None:
            return jsonify({
                "success": True,
                "message": "웹캠 분석이 이미 실행 중입니다."
            })

        try:
            # 웹캠 분석용 YOLO 모델 초기화
            person_model, helmet_model, vest_model = load_models()

            webcam_state = {
                "person_model": person_model,
                "helmet_model": helmet_model,
                "vest_model": vest_model,
                "worker_state_history": {}
            }

            return jsonify({
                "success": True,
                "message": "웹캠 AI 분석이 시작되었습니다."
            })

        except Exception as e:

            webcam_state = None
            app.logger.exception("웹캠 모델 초기화 실패")

            return jsonify({
                "success": False,
                "message": str(e)
            }), 500


@app.route("/webcam/frame", methods=["POST"])
def process_webcam_frame():

    global webcam_state

    if "frame" not in request.files:
        return jsonify({
            "success": False,
            "message": "웹캠 프레임이 없습니다."
        }), 400

    file = request.files["frame"]

    image_bytes = file.read()

    frame_array = np.frombuffer(image_bytes, dtype=np.uint8)

    frame = cv2.imdecode(
        frame_array,
        cv2.IMREAD_COLOR
    )

    if frame is None:
        return jsonify({
            "success": False,
            "message": "웹캠 이미지를 읽을 수 없습니다."
        }), 400

    try:

        with webcam_lock:

            if webcam_state is None:
                return jsonify({
                    "success": False,
                    "message": "웹캠 분석이 종료되었습니다."
                }), 400

            # 프레임 분석
            analysis = analyze_video_frame(
                frame,
                webcam_state["person_model"],
                webcam_state["helmet_model"],
                webcam_state["vest_model"]
            )

            # 최근 판정 결과 안정화
            analysis["people"] = stabilize_worker_states(
                analysis["people"],
                webcam_state["worker_state_history"]
            )

            # 탐지 결과 그리기
            result_frame = render_safety_frame(
                frame,
                analysis
            )

            # JPEG 인코딩
            success, encoded = cv2.imencode(
                ".jpg",
                result_frame,
                [cv2.IMWRITE_JPEG_QUALITY, 90]
            )

            if not success:
                raise RuntimeError("결과 이미지 인코딩 실패")

            # 현재 프레임의 통계
            people = analysis["people"]

            from collections import Counter

            counts = Counter(
                person["status"] for person in people
            )

            # 프론트엔드 위험 팝업용 작업자별 정보
            danger_workers = [
                {
                    "worker_id": int(person["worker_id"]),
                    "helmet": person.get("helmet", "UNKNOWN"),
                    "vest": person.get("vest", "UNKNOWN")
                }
                for person in people
                if person.get("status") == "DANGER"
            ]

            headers = {
                "X-Worker-Count": str(len(people)),
                "X-Normal-Count": str(counts["NORMAL"]),
                "X-Warning-Count": str(counts["WARNING"]),
                "X-Danger-Count": str(counts["DANGER"]),
                "X-Uncertain-Count": str(counts["UNCERTAIN"]),
                "X-Danger-Workers": json.dumps(danger_workers, ensure_ascii=False),
                "Cache-Control": "no-store"
            }

            return Response(
                encoded.tobytes(),
                mimetype="image/jpeg",
                headers=headers
            )

    except Exception as e:

        app.logger.exception("웹캠 프레임 분석 실패")

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.route("/webcam/stop", methods=["POST"])
def stop_webcam():

    global webcam_state

    with webcam_lock:
        webcam_state = None

    return jsonify({
        "success": True,
        "message": "웹캠 분석이 종료되었습니다."
    })


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )


