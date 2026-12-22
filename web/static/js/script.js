
let selectedFile = null;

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

const equipmentClass = {
    WORN: "worn",
    NOT_WORN: "not-worn",
    UNKNOWN: "unknown"
};

const allowedExtensions = ["jpg", "jpeg", "png", "bmp", "webp"];


$(function () {

    // -----------------------------------
    // 1. 메뉴 이동 및 현재 위치 표시
    // -----------------------------------

    $(window).on("scroll", function () {

        const scrollTop = $(window).scrollTop() + 200;

        $(".menu a").each(function () {

            const target = $($(this).attr("href"));

            if (
                target.offset().top <= scrollTop &&
                target.offset().top + target.outerHeight() > scrollTop
            ) {
                $(".menu a").removeClass("active");
                $(this).addClass("active");
            }
        });
    });

    $("#topBtn").on("click", function () {
        $("html, body").scrollTop(0);
    });


    // -----------------------------------
    // 2. 사진 첨부 (클릭 / 드래그)
    // -----------------------------------

    $("#dropZone").on("click", function () {
        $("#imageInput").trigger("click");
    });

    $("#imageInput").on("change", function () {
        setFile(this.files[0]);
        this.value = "";
    });

    $("#dropZone").on("dragenter dragover", function (e) {
        e.preventDefault();
        $(this).addClass("dragover");
    });

    $("#dropZone").on("dragleave drop", function (e) {
        e.preventDefault();
        $(this).removeClass("dragover");
    });

    $("#dropZone").on("drop", function (e) {
        setFile(e.originalEvent.dataTransfer.files[0]);
    });

    // 파일 확인 및 미리보기
    function setFile(file) {

        if (!file) return;

        const extension = file.name.split(".").pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            $("#predictMessage")
                .addClass("error")
                .text("지원하지 않는 이미지 형식입니다.");
            return;
        }

        selectedFile = file;

        $("#previewImage")
            .attr("src", URL.createObjectURL(file))
            .prop("hidden", false);

        $("#dropGuide").prop("hidden", true);
        $("#fileName").text(file.name);
        $("#predictBtn").prop("disabled", false);
        $("#predictMessage").removeClass("error").text("예측하기 버튼을 눌러 주세요.");
    }


    // -----------------------------------
    // 3. 신뢰도 슬라이더
    // -----------------------------------

    $("#confRange").on("input", function () {
        $("#confValue").text(Number(this.value).toFixed(2));
    });


    // -----------------------------------
    // 4. AI 예측 요청 (ajax)
    // -----------------------------------

    $("#predictBtn").on("click", function () {

        if (!selectedFile) return;

        const formData = new FormData();
        formData.append("image", selectedFile);
        formData.append("conf", $("#confRange").val());

        $("#predictBtn").prop("disabled", true);
        $("#loading").prop("hidden", false);
        $("#predictMessage").removeClass("error").text("AI 분석 중입니다...");

        $.ajax({
            url: "/predict",
            type: "POST",
            data: formData,
            processData: false,
            contentType: false,

            success: function (data) {

                if (!data.success) {
                    $("#predictMessage").addClass("error").text(data.message);
                    return;
                }

                renderResult(data);

                $("#predictMessage").text(
                    `${data.message} (${data.times.total} ms)`
                );
            },

            error: function (xhr) {

                const message = xhr.responseJSON
                    ? xhr.responseJSON.message
                    : "서버와 통신할 수 없습니다.";

                $("#predictMessage").addClass("error").text(message);
            },

            complete: function () {
                $("#predictBtn").prop("disabled", false);
                $("#loading").prop("hidden", true);
            }
        });
    });


    // -----------------------------------
    // 5. 예측 결과 출력
    // -----------------------------------

    function renderResult(data) {

        const counts = data.status_counts;

        // 결과 이미지
        $("#resultImage").attr("src", data.image).prop("hidden", false);
        $("#resultPlaceholder").prop("hidden", true);

        // 상태 카드
        $("#totalCount").text(data.people.length);
        $("#normalCount").text(counts.NORMAL);
        $("#warningCount").text(counts.WARNING);
        $("#dangerCount").text(counts.DANGER);
        $("#uncertainCount").text(counts.UNCERTAIN);

        // 예측 성능
        $("#totalTime").text(`${data.times.total} ms`);
        $("#avgConf").text(data.avg_conf.toFixed(3));
        $("#imageSize").text(`${data.width}×${data.height}`);

        $("#personDetect").text(data.detections.person);
        $("#helmetDetect").text(data.detections.helmet);
        $("#vestDetect").text(data.detections.vest);

        // 모델별 추론 시간 그래프
        const timeItems = [
            { label: "사람 탐지 (YOLO11s)", value: data.times.person },
            { label: "안전모 탐지 (YOLO11s)", value: data.times.helmet },
            { label: "안전조끼 탐지 (YOLO11n)", value: data.times.vest }
        ];

        const maxTime = Math.max(...timeItems.map(item => item.value), 1);

        $("#timeBars").empty();

        timeItems.forEach(item => {
            $("#timeBars").append(`
                <div class="bar-item">
                    <div class="bar-info">
                        <span>${item.label}</span>
                        <strong>${item.value} ms</strong>
                    </div>
                    <div class="bar-track">
                        <div class="bar-fill" style="width: ${item.value / maxTime * 100}%"></div>
                    </div>
                </div>
            `);
        });

        // 작업자별 테이블
        $("#workerTableBody").empty();

        data.people.forEach(person => {

            const helmetConf = person.helmet_conf !== null ? ` (${person.helmet_conf})` : "";
            const vestConf = person.vest_conf !== null ? ` (${person.vest_conf})` : "";

            $("#workerTableBody").append(`
                <tr>
                    <td>Worker ${person.worker_id}</td>
                    <td>${person.confidence.toFixed(3)}</td>
                    <td class="${equipmentClass[person.helmet]}">${equipmentLabels[person.helmet]}${helmetConf}</td>
                    <td class="${equipmentClass[person.vest]}">${equipmentLabels[person.vest]}${vestConf}</td>
                    <td><span class="badge ${person.status.toLowerCase()}">${statusLabels[person.status]}</span></td>
                </tr>
            `);
        });

        $("#emptyMessage").prop("hidden", data.people.length > 0);

        $("#resultArea").prop("hidden", false);
    }


    // -----------------------------------
    // 6. 초기화
    // -----------------------------------

    $("#resetBtn").on("click", function () {

        selectedFile = null;

        $("#previewImage").attr("src", "").prop("hidden", true);
        $("#dropGuide").prop("hidden", false);
        $("#fileName").text("선택된 파일 없음");
        $("#predictBtn").prop("disabled", true);
        $("#predictMessage").removeClass("error").text("");

        $("#resultImage").attr("src", "").prop("hidden", true);
        $("#resultPlaceholder").prop("hidden", false);
        $("#resultArea").prop("hidden", true);
    });
});
