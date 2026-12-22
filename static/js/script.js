
const videoInput = document.getElementById("video");

const uploadBtn = document.getElementById("uploadBtn");
const analyzeBtn = document.getElementById("analyzeBtn");

const uploadMessage = document.getElementById("uploadMessage");
const analysisMessage = document.getElementById("analysisMessage");

const resultSection = document.getElementById("resultSection");
const resultVideo = document.getElementById("resultVideo");

const tableBody = document.getElementById("workerTableBody");
const workerSearch = document.getElementById("workerSearch");
const statusFilter = document.getElementById("statusFilter");
const resetFilter = document.getElementById("resetFilter");

const filteredCount = document.getElementById("filteredCount");
const emptyTableMessage = document.getElementById("emptyTableMessage");

let uploadedFilename = null;
let workerList = [];

const statusLabels = {
    NORMAL: "정상",
    WARNING: "주의",
    DANGER: "위험",
    UNCERTAIN: "불확실"
};

const equipmentLabels = {
    WORN: "착용",
    NOT_WORN: "미착용",
    UNKNOWN: "미확인"
};

const statusColors = {
    NORMAL: "#16a34a",
    WARNING: "#d97706",
    DANGER: "#dc2626",
    UNCERTAIN: "#9333ea"
};


// -----------------------------------
// 공통 함수
// -----------------------------------

function setText(id, value) {
    document.getElementById(id).textContent = value;
}

function setProgress(id, rate) {
    const element = document.getElementById(id);

    element.style.width =
        `${Math.min(100, Math.max(0, rate))}%`;
}

function getRate(worn, notWorn) {
    const valid = worn + notWorn;

    if (valid === 0) return 0;

    return Number((worn / valid * 100).toFixed(1));
}



 // -----------------------------------
 // 1. 동영상 업로드
 // -----------------------------------

 // 업로드 버튼 클릭 → 파일 선택 창 열기
 uploadBtn.addEventListener("click", () => {
     videoInput.click();
 });

 // 파일 선택 즉시 자동 업로드
 videoInput.addEventListener("change", async () => {

     const file = videoInput.files[0];

     if (!file) return;

     const allowedExtensions = ["mp4", "avi", "mov", "mkv"];
     const extension = file.name.split(".").pop().toLowerCase();

     if (!allowedExtensions.includes(extension)) {
         uploadMessage.textContent =
             "지원하지 않는 동영상 형식입니다.";
         videoInput.value = "";
         return;
     }

     const formData = new FormData();
     formData.append("video", file);

     uploadBtn.disabled = true;
     analyzeBtn.disabled = true;

     uploadMessage.textContent =
         `"${file.name}" 업로드 중...`;

     try {

         const response = await fetch("/upload", {
             method: "POST",
             body: formData
         });

         const data = await response.json();

         if (!response.ok || !data.success) {
             throw new Error(data.message || "업로드 실패");
         }

         uploadedFilename = data.filename;

         uploadMessage.textContent =
             `업로드 완료: ${file.name}`;

         // 분석 버튼 활성화
         analyzeBtn.disabled = false;

         // 이전 분석 결과 초기화
         resultSection.hidden = true;

     } catch (error) {

         uploadedFilename = null;

         uploadMessage.textContent =
             `업로드 실패: ${error.message}`;

     } finally {

         uploadBtn.disabled = false;

         // 같은 파일을 다시 선택할 수 있도록 초기화
         videoInput.value = "";
     }
 });



// -----------------------------------
// 2. 통계 카드 출력
// -----------------------------------

function renderSummary(summary) {

    const counts = summary.status_counts || {};

    setText("totalWorkers", `${summary.total_workers}명`);

    setText("normalCount", `${counts.NORMAL || 0}명`);
    setText("warningCount", `${counts.WARNING || 0}명`);
    setText("dangerCount", `${counts.DANGER || 0}명`);
    setText("uncertainCount", `${counts.UNCERTAIN || 0}명`);
}


// -----------------------------------
// 3. 작업자 상태 그래프
// -----------------------------------

function renderStatusChart(summary) {

    const counts = summary.status_counts || {};

    const chart = document.getElementById("statusChart");

    const items = [
        { key: "NORMAL", label: "정상" },
        { key: "WARNING", label: "주의" },
        { key: "DANGER", label: "위험" },
        { key: "UNCERTAIN", label: "불확실" }
    ];

    chart.replaceChildren();

    const total = summary.total_workers || 0;

    items.forEach(item => {

        const count = counts[item.key] || 0;

        const rate = total > 0
            ? count / total * 100
            : 0;

        const row = document.createElement("div");
        row.className = "bar-item";

        const info = document.createElement("div");
        info.className = "bar-info";

        const label = document.createElement("span");
        label.textContent = item.label;

        const value = document.createElement("strong");
        value.textContent =
            `${count}명 (${rate.toFixed(1)}%)`;

        info.append(label, value);

        const track = document.createElement("div");
        track.className = "bar-track";

        const fill = document.createElement("div");
        fill.className = "bar-fill";
        fill.style.width = `${rate}%`;
        fill.style.backgroundColor = statusColors[item.key];

        track.appendChild(fill);

        row.append(info, track);
        chart.appendChild(row);
    });
}


// -----------------------------------
// 4. 보호구 전체 착용률 그래프
// -----------------------------------

function renderEquipmentRates(workers) {

    let helmetWorn = 0;
    let helmetNotWorn = 0;

    let vestWorn = 0;
    let vestNotWorn = 0;

    workers.forEach(worker => {

        helmetWorn += Number(worker.helmet_worn_count || 0);
        helmetNotWorn += Number(worker.helmet_not_worn_count || 0);

        vestWorn += Number(worker.vest_worn_count || 0);
        vestNotWorn += Number(worker.vest_not_worn_count || 0);
    });

    const helmetRate = getRate(
        helmetWorn,
        helmetNotWorn
    );

    const vestRate = getRate(
        vestWorn,
        vestNotWorn
    );

    setText("helmetRate", `${helmetRate}%`);
    setText("vestRate", `${vestRate}%`);

    setProgress("helmetRateBar", helmetRate);
    setProgress("vestRateBar", vestRate);

    setText(
        "helmetRateDetail",
        `착용 ${helmetWorn}회 / 유효 판정 ${helmetWorn + helmetNotWorn}회`
    );

    setText(
        "vestRateDetail",
        `착용 ${vestWorn}회 / 유효 판정 ${vestWorn + vestNotWorn}회`
    );
}


// -----------------------------------
// 5. 작업자별 테이블
// -----------------------------------

function renderWorkerTable() {

    const keyword = workerSearch.value
        .trim()
        .toLowerCase();

    const selectedStatus = statusFilter.value;

    // 검색 및 상태 필터
    let filteredWorkers = workerList.filter(worker => {

        const matchesSearch =
            String(worker.worker_id)
                .toLowerCase()
                .includes(keyword);

        const matchesStatus =
            selectedStatus === "ALL" ||
            worker.status === selectedStatus;

        return matchesSearch && matchesStatus;
    });

    // 위험 → 주의 → 불확실 → 정상 순으로 표시
    const priority = {
        DANGER: 0,
        WARNING: 1,
        UNCERTAIN: 2,
        NORMAL: 3
    };

    filteredWorkers.sort((a, b) => {

        const statusDiff =
            priority[a.status] - priority[b.status];

        if (statusDiff !== 0) return statusDiff;

        return a.worker_id - b.worker_id;
    });

    tableBody.replaceChildren();

    filteredWorkers.forEach(worker => {

        const row = document.createElement("tr");

        row.classList.add(
            `row-${worker.status.toLowerCase()}`
        );

        const values = [
            `Worker ${worker.worker_id}`,

            equipmentLabels[worker.helmet] || "미확인",
            worker.helmet_worn_count ?? 0,
            worker.helmet_not_worn_count ?? 0,
            `${worker.helmet_worn_rate ?? 0}%`,

            equipmentLabels[worker.vest] || "미확인",
            worker.vest_worn_count ?? 0,
            worker.vest_not_worn_count ?? 0,
            `${worker.vest_worn_rate ?? 0}%`,

            statusLabels[worker.status] || worker.status,
            `${worker.detection_count}회`
        ];

        values.forEach((value, index) => {

            const cell = document.createElement("td");
            cell.textContent = value;

            // 최종 판정 배지
            if (index === 9) {

                const badge = document.createElement("span");

                badge.className =
                    `status-badge ${worker.status.toLowerCase()}`;

                badge.textContent = value;

                cell.replaceChildren(badge);
            }

            // 보호구 미착용 상태 강조
            if (index === 1 && worker.helmet === "NOT_WORN") {
                cell.classList.add("text-danger");
            }

            if (index === 5 && worker.vest === "NOT_WORN") {
                cell.classList.add("text-danger");
            }

            row.appendChild(cell);
        });

        tableBody.appendChild(row);
    });

    filteredCount.textContent =
        `${filteredWorkers.length}명 표시`;

    emptyTableMessage.hidden =
        filteredWorkers.length !== 0;
}


// -----------------------------------
// 6. 검색 및 필터 이벤트
// -----------------------------------

workerSearch.addEventListener("input", renderWorkerTable);

statusFilter.addEventListener("change", renderWorkerTable);

resetFilter.addEventListener("click", () => {

    workerSearch.value = "";
    statusFilter.value = "ALL";

    renderWorkerTable();
});


// -----------------------------------
// 7. AI 안전 분석
// -----------------------------------

analyzeBtn.addEventListener("click", async () => {

    if (!uploadedFilename) {
        analysisMessage.textContent =
            "먼저 동영상을 업로드해 주세요.";
        return;
    }

    analyzeBtn.disabled = true;

    analysisMessage.textContent =
        "AI 안전 분석 진행 중...";

    resultSection.hidden = true;

    try {

        const response = await fetch("/analyze", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                filename: uploadedFilename
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "분석 실패");
        }

        const summary = data.summary.worker_summary;

        if (!summary || !Array.isArray(summary.workers)) {
            throw new Error("작업자 분석 결과 형식이 올바르지 않습니다.");
        }

        // 작업자 데이터 저장
        workerList = summary.workers;

        // 통계 카드
        renderSummary(summary);

        // 작업자 상태 그래프
        renderStatusChart(summary);

        // 보호구 착용률
        renderEquipmentRates(workerList);

        // 검색 및 필터 초기화
        workerSearch.value = "";
        statusFilter.value = "ALL";

        // 작업자별 테이블
        renderWorkerTable();

        // 결과 영상
        resultVideo.src =
            `/outputs/${encodeURIComponent(data.result_video)}`;

        resultSection.hidden = false;

        resultVideo.load();

        analysisMessage.textContent = data.message;

        // 결과 영역으로 이동
        resultSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {

        analysisMessage.textContent = error.message;

    } finally {

        analyzeBtn.disabled = false;

    }
});


// -----------------------------------
// 8. 실시간 웹캠 안전 분석
// -----------------------------------
(() => {
    const source = document.getElementById("webcamSource");
    const result = document.getElementById("webcamResult");
    const canvas = document.getElementById("webcamCanvas");
    const placeholder = document.getElementById("webcamPlaceholder");
    const startBtn = document.getElementById("webcamStartBtn");
    const stopBtn = document.getElementById("webcamStopBtn");
    const status = document.getElementById("webcamStatus");
    const message = document.getElementById("webcamMessage");

    if (!source || !result || !canvas || !startBtn || !stopBtn) return;

    const context = canvas.getContext("2d");
    let stream = null;
    let running = false;
    let sending = false;
    let previousUrl = null;

    // 웹캠 전송 최적화: 원본 1280x720을 그대로 전송하지 않고
    // 최대 960px 너비로 축소해 인코딩/전송/응답 이미지 디코딩 부담을 줄인다.
    const MAX_FRAME_WIDTH = 960;
    const JPEG_QUALITY = 0.75;

    const setCount = (id, value) => {
        const node = document.getElementById(id);
        if (node) node.textContent = String(value ?? 0);
    };


    // DANGER 상태가 처음 감지되면 작업자별 팝업을 한 번 표시한다.
    const dangerModal = document.getElementById("dangerAlertModal");
    const dangerWorkerList = document.getElementById("dangerWorkerList");
    const dangerConfirmBtn = document.getElementById("dangerAlertConfirm");
    const dangerStreaks = new Map();
    const dangerNotified = new Set();
    const kakaoAlertLastSentAt = new Map();
    const KAKAO_ALERT_COOLDOWN_MS = 60 * 1000;


    function equipmentText(value) {
        if (value === "NOT_WORN") return "미착용";
        if (value === "WORN") return "착용";
        return "미확인";
    }

    function showDangerPopup(workers) {
        if (!dangerModal || !dangerWorkerList || workers.length === 0) return;

        // 팝업이 열려 있는 동안 새로 감지된 작업자도 목록에 추가한다.
        const existingIds = new Set(
            [...dangerWorkerList.querySelectorAll("[data-worker-id]")]
                .map(node => node.dataset.workerId)
        );

        workers.forEach(worker => {
            const id = String(worker.worker_id);
            if (existingIds.has(id)) return;

            const card = document.createElement("div");
            card.className = "danger-worker-card";
            card.dataset.workerId = id;

            const title = document.createElement("strong");
            title.className = "danger-worker-title";
            title.textContent = `Worker #${id}`;

            const helmet = document.createElement("span");
            helmet.textContent = `안전모: ${equipmentText(worker.helmet)}`;

            const vest = document.createElement("span");
            vest.textContent = `안전조끼: ${equipmentText(worker.vest)}`;

            card.append(title, helmet, vest);
            dangerWorkerList.appendChild(card);
        });

        dangerModal.hidden = false;
        if (dangerConfirmBtn) dangerConfirmBtn.focus();
    }

    function updateDangerAlerts(response) {
        let dangerWorkers = [];

        try {
            dangerWorkers = JSON.parse(
                response.headers.get("X-Danger-Workers") || "[]"
            );
        } catch (error) {
            console.warn("위험 작업자 정보 해석 실패:", error);
        }

        const currentDangerIds = new Set(
            dangerWorkers.map(worker => String(worker.worker_id))
        );

        // 현재 위험하지 않은 작업자는 연속 감지 횟수와 알림 이력을 초기화한다.
        for (const workerId of dangerStreaks.keys()) {
            if (!currentDangerIds.has(workerId)) {
                dangerStreaks.delete(workerId);
                dangerNotified.delete(workerId);
            }
        }

        const newlyConfirmed = [];

        dangerWorkers.forEach(worker => {
            const workerId = String(worker.worker_id);
            const streak = (dangerStreaks.get(workerId) || 0) + 1;
            dangerStreaks.set(workerId, streak);

            if (streak >= 1 && !dangerNotified.has(workerId)) {
                dangerNotified.add(workerId);
                newlyConfirmed.push(worker);
            }
        });

        if (newlyConfirmed.length > 0) {
            showDangerPopup(newlyConfirmed);

            const now = Date.now();
            newlyConfirmed.forEach(worker => {
                const workerId = String(worker.worker_id);
                const lastSentAt = kakaoAlertLastSentAt.get(workerId) || 0;
                if (now - lastSentAt < KAKAO_ALERT_COOLDOWN_MS) return;
                kakaoAlertLastSentAt.set(workerId, now);

                fetch("/kakao/alert", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        worker_id: worker.worker_id,
                        helmet: worker.helmet,
                        vest: worker.vest
                    })
                }).catch(error => {
                    console.warn("카카오 위험 알림 요청 실패:", error);
                });
            });
        }
    }

    function closeDangerPopup() {
        if (dangerModal) dangerModal.hidden = true;
        if (dangerWorkerList) dangerWorkerList.replaceChildren();
    }

    if (dangerConfirmBtn) {
        dangerConfirmBtn.addEventListener("click", closeDangerPopup);
    }

    if (dangerModal) {
        dangerModal.addEventListener("click", event => {
            if (event.target.classList.contains("danger-modal-backdrop")) {
                closeDangerPopup();
            }
        });
    }

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && dangerModal && !dangerModal.hidden) {
            closeDangerPopup();
        }
    });

    function resetCounts() {
        ["liveWorkerCount", "liveNormalCount", "liveWarningCount",
         "liveDangerCount", "liveUncertainCount"].forEach(id => setCount(id, 0));
    }

    function releaseCamera() {
        if (stream) stream.getTracks().forEach(track => track.stop());
        stream = null;
        source.srcObject = null;
    }

    function clearImage() {
        result.hidden = true;
        result.removeAttribute("src");
        if (previousUrl) URL.revokeObjectURL(previousUrl);
        previousUrl = null;
        placeholder.hidden = false;
    }

    async function stopWebcam() {
        running = false;
        startBtn.disabled = false;
        stopBtn.disabled = true;
        status.textContent = "연결 종료";
        releaseCamera();
        clearImage();
        try {
            await fetch("/webcam/stop", { method: "POST" });
        } catch (error) {
            console.warn("웹캠 종료 요청 실패:", error);
        }
    }

    async function sendFrame() {
        if (!running || sending) return;
        if (source.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) {
            window.setTimeout(sendFrame, 150);
            return;
        }

        sending = true;
        try {
            const sourceWidth = source.videoWidth || 640;
            const sourceHeight = source.videoHeight || 480;
            const scale = Math.min(1, MAX_FRAME_WIDTH / sourceWidth);
            const width = Math.round(sourceWidth * scale);
            const height = Math.round(sourceHeight * scale);

            // 캔버스 크기를 실제 전송 크기로 설정
            if (canvas.width !== width) canvas.width = width;
            if (canvas.height !== height) canvas.height = height;
            context.drawImage(source, 0, 0, width, height);

            const blob = await new Promise(resolve =>
                canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY)
            );
            if (!blob) throw new Error("웹캠 프레임을 생성하지 못했습니다.");

            const form = new FormData();
            form.append("frame", blob, "webcam.jpg");

            const response = await fetch("/webcam/frame", {
                method: "POST",
                body: form
            });

            if (!response.ok) {
                let detail = "프레임 분석 요청에 실패했습니다.";
                try {
                    const data = await response.json();
                    detail = data.message || detail;
                } catch (_) {}
                throw new Error(detail);
            }

            const imageBlob = await response.blob();
            if (!running) return;

            const url = URL.createObjectURL(imageBlob);
            if (previousUrl) URL.revokeObjectURL(previousUrl);
            previousUrl = url;
            result.src = url;
            result.hidden = false;
            placeholder.hidden = true;

            setCount("liveWorkerCount", response.headers.get("X-Worker-Count"));
            setCount("liveNormalCount", response.headers.get("X-Normal-Count"));
            setCount("liveWarningCount", response.headers.get("X-Warning-Count"));
            setCount("liveDangerCount", response.headers.get("X-Danger-Count"));
            setCount("liveUncertainCount", response.headers.get("X-Uncertain-Count"));

            // 현재 프레임의 위험 작업자 정보를 확인
            updateDangerAlerts(response);

            status.textContent = "분석 중";
            message.textContent = "실시간 안전 분석이 실행 중입니다.";
        } catch (error) {
            message.textContent = `웹캠 분석 오류: ${error.message}`;
            await stopWebcam();
        } finally {
            sending = false;
            if (running) window.setTimeout(sendFrame, 50);
        }
    }

    startBtn.addEventListener("click", async () => {
        if (running) return;
        startBtn.disabled = true;
        status.textContent = "초기화 중";
        message.textContent = "카메라 연결 및 AI 모델 초기화 중...";

        try {
            if (!navigator.mediaDevices?.getUserMedia) {
                throw new Error("웹캠은 localhost 또는 HTTPS 환경에서 사용해 주세요.");
            }

            stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 960 },
                    height: { ideal: 540 },
                    frameRate: { ideal: 24, max: 24 }
                },
                audio: false
            });
            source.srcObject = stream;
            await source.play();

            const response = await fetch("/webcam/start", { method: "POST" });
            const data = await response.json();
            if (!response.ok || !data.success) {
                throw new Error(data.message || "AI 모델 초기화에 실패했습니다.");
            }

            resetCounts();
            running = true;
            stopBtn.disabled = false;
            status.textContent = "분석 중";
            message.textContent = "웹캠 AI 분석을 시작했습니다.";
            sendFrame();
        } catch (error) {
            releaseCamera();
            startBtn.disabled = false;
            stopBtn.disabled = true;
            status.textContent = "연결 실패";
            message.textContent = `시작 실패: ${error.message}`;
            try { await fetch("/webcam/stop", { method: "POST" }); } catch (_) {}
        }
    });

    stopBtn.addEventListener("click", stopWebcam);

    window.addEventListener("beforeunload", () => {
        running = false;
        releaseCamera();
        navigator.sendBeacon("/webcam/stop");
    });

    resetCounts();
})();
