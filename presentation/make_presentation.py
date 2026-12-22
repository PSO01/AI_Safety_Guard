
"""
AI_Safety_Guard 발표자료 생성 스크립트

- 기존 프로젝트 코드는 수정하지 않고, 분석 결과 수치만 사용한다.
- 성능 수치 출처
    * 사람 탐지: evaluation/results/person_model_comparison.csv
    * 보호구 모델: 각 데이터셋 test split 재평가 결과 (Ultralytics val)
    * 학습 곡선: runs/detect/vest_yolo11n/results.csv
    * 파이프라인: construction_test.mp4 전체 프레임 벤치마크 (RTX 3060)
"""

import csv
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn


# =====================================
# 1. 기본 경로 설정
# =====================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
ASSET_DIR = BASE_DIR / "assets"

OUTPUT_PATH = BASE_DIR / "AI_Safety_Guard_발표자료.pptx"


# =====================================
# 2. 디자인 설정 (템플릿 기준)
# =====================================

FONT = "맑은 고딕"

RED = RGBColor(0xE5, 0x2D, 0x27)
RED_LIGHT = RGBColor(0xFC, 0xE4, 0xE2)
DARK = RGBColor(0x33, 0x33, 0x33)
TEXT = RGBColor(0x40, 0x40, 0x40)
GRAY = RGBColor(0x80, 0x80, 0x80)
BOX = RGBColor(0xE8, 0xE8, 0xE8)
LINE = RGBColor(0xD9, 0xD9, 0xD9)
BG = RGBColor(0xFA, 0xFA, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

# 안전 상태 색상 (프로젝트 STATUS_COLORS와 동일 계열)
STATUS_GREEN = RGBColor(0x00, 0xA8, 0x3C)
STATUS_ORANGE = RGBColor(0xFF, 0x9F, 0x1A)
STATUS_PURPLE = RGBColor(0xB0, 0x3C, 0xD8)

PROJECT_LABEL = "AI Safety Guard"
DATE_TEXT = "2026.12.14"

SLIDE_W = 13.333
SLIDE_H = 7.5

prs = Presentation()
prs.slide_width = Inches(SLIDE_W)
prs.slide_height = Inches(SLIDE_H)

BLANK = prs.slide_layouts[6]


# =====================================
# 3. 공통 그리기 함수
# =====================================

def set_run_font(run, size, bold=False, color=TEXT):
    """한글(ea)과 영문(latin) 폰트를 함께 지정한다."""
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = FONT

    rpr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        element = rpr.find(qn(tag))
        if element is None:
            element = rpr.makeelement(qn(tag), {})
            rpr.append(element)
        element.set("typeface", FONT)


def add_text(slide, x, y, w, h, lines, size=22, bold=False, color=TEXT,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.1):
    """
    lines: 문자열 또는 리스트
    리스트 원소는 문자열 또는 (문자열, 옵션 dict)
    """
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.02)

    if isinstance(lines, str):
        lines = [lines]

    for i, line in enumerate(lines):
        option = {}
        if isinstance(line, tuple):
            line, option = line

        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = option.get("align", align)
        p.line_spacing = spacing
        p.space_after = Pt(option.get("space_after", 4))

        run = p.add_run()
        run.text = line
        set_run_font(
            run,
            option.get("size", size),
            option.get("bold", bold),
            option.get("color", color)
        )

    return box


def add_rect(slide, x, y, w, h, fill=BOX, shape=MSO_SHAPE.RECTANGLE,
             line=None, radius=None):
    rect = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    rect.fill.solid()
    rect.fill.fore_color.rgb = fill

    if line is None:
        rect.line.fill.background()
    else:
        rect.line.color.rgb = line
        rect.line.width = Pt(1.5)

    rect.shadow.inherit = False

    if radius is not None:
        rect.adjustments[0] = radius

    return rect


def add_pill(slide, x, y, w, h, text, size=22, fill=RED, color=WHITE, bold=True):
    pill = add_rect(slide, x, y, w, h, fill=fill,
                    shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    tf = pill.text_frame
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE

    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    set_run_font(run, size, bold, color)
    return pill


def add_circle(slide, x, y, d, text, size=22, fill=RED, color=WHITE):
    circle = add_rect(slide, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    tf = circle.text_frame
    tf.margin_left = tf.margin_right = Inches(0)
    tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE

    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    set_run_font(run, size, True, color)
    return circle


def add_line(slide, x1, y1, x2, y2, color=LINE, width=1.0):
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    connector.line.color.rgb = color
    connector.line.width = Pt(width)
    return connector


def set_background(slide, color=BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def new_slide(title):
    """템플릿 공통 레이아웃: 프로젝트 라벨 + 빨간 제목 + 하단 구분선"""
    slide = prs.slides.add_slide(BLANK)
    set_background(slide)

    add_text(slide, 0.6, 0.3, 6, 0.45, PROJECT_LABEL, size=22, bold=True, color=RED)
    add_text(slide, 0.6, 0.72, 12, 0.7, title, size=34, bold=True, color=RED)
    add_line(slide, 0.6, 7.05, SLIDE_W - 0.6, 7.05)

    return slide


def style_chart(chart, size=22):
    chart.has_title = False
    chart.font.size = Pt(size)
    chart.font.name = FONT
    chart.font.color.rgb = TEXT


def add_table(slide, x, y, w, rows, col_widths, row_h=0.62, size=22,
              highlight_rows=()):
    n_rows, n_cols = len(rows), len(rows[0])

    shape = slide.shapes.add_table(
        n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(row_h * n_rows)
    )
    table = shape.table

    for c, cw in enumerate(col_widths):
        table.columns[c].width = Inches(cw)

    for r in range(n_rows):
        table.rows[r].height = Inches(row_h)

        for c in range(n_cols):
            cell = table.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE

            if r == 0:
                fill, color, bold = RED, WHITE, True
            elif r in highlight_rows:
                fill, color, bold = RED_LIGHT, DARK, True
            else:
                fill = WHITE if r % 2 else RGBColor(0xF2, 0xF2, 0xF2)
                color, bold = TEXT, False

            cell.fill.solid()
            cell.fill.fore_color.rgb = fill

            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = str(rows[r][c])
            set_run_font(run, size, bold, color)

    return table


def add_problem_rows(slide, items, y0=1.75, row_h=1.6):
    """문제점 → 해결책 → 결과 3단 구성"""
    headers = [("문제점", 0.6, 3.9), ("해결책", 4.85, 4.6), ("결과", 9.8, 2.93)]

    for text, x, w in headers:
        add_text(slide, x, y0, w, 0.45, text, size=24, bold=True,
                 color=RED if text != "문제점" else DARK, align=PP_ALIGN.CENTER)

    y = y0 + 0.6
    for problem, solution, result in items:
        add_rect(slide, 0.6, y, 3.9, row_h - 0.2, fill=BOX)
        add_text(slide, 0.75, y, 3.6, row_h - 0.2, problem, size=22,
                 color=DARK, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)

        arrow = slide.shapes.add_shape(
            MSO_SHAPE.RIGHT_ARROW, Inches(4.55), Inches(y + row_h / 2 - 0.3),
            Inches(0.25), Inches(0.4)
        )
        arrow.fill.solid()
        arrow.fill.fore_color.rgb = RED
        arrow.line.fill.background()

        add_rect(slide, 4.85, y, 4.6, row_h - 0.2, fill=WHITE, line=RED)
        add_text(slide, 5.0, y, 4.3, row_h - 0.2, solution, size=22,
                 color=DARK, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)

        arrow2 = slide.shapes.add_shape(
            MSO_SHAPE.RIGHT_ARROW, Inches(9.5), Inches(y + row_h / 2 - 0.3),
            Inches(0.25), Inches(0.4)
        )
        arrow2.fill.solid()
        arrow2.fill.fore_color.rgb = RED
        arrow2.line.fill.background()

        add_rect(slide, 9.8, y, 2.93, row_h - 0.2, fill=RED)
        add_text(slide, 9.85, y, 2.83, row_h - 0.2, result, size=22, bold=True,
                 color=WHITE, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)

        y += row_h


# =====================================
# 4. 성능 데이터 로드
# =====================================

def load_person_results():
    path = PROJECT_DIR / "evaluation" / "results" / "person_model_comparison.csv"
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_training_curve(run_name):
    path = PROJECT_DIR / "runs" / "detect" / run_name / "results.csv"
    with open(path, encoding="utf-8") as f:
        rows = [{k.strip(): v for k, v in row.items()} for row in csv.DictReader(f)]

    epochs = [int(float(r["epoch"])) for r in rows]
    map50 = [float(r["metrics/mAP50(B)"]) for r in rows]
    map5095 = [float(r["metrics/mAP50-95(B)"]) for r in rows]
    return epochs, map50, map5095


person_results = load_person_results()


# =====================================
# 5. 슬라이드 작성
# =====================================

# -------------------------------------
# 01. 표지
# -------------------------------------

slide = prs.slides.add_slide(BLANK)
set_background(slide, WHITE)

add_text(slide, 9.8, 0.5, 2.9, 0.45, DATE_TEXT, size=22, color=DARK, align=PP_ALIGN.RIGHT)
add_text(slide, 1.2, 2.55, 11, 0.8, "AI Safety Guard", size=38, bold=True, color=DARK)
add_text(slide, 1.2, 3.4, 11, 0.6, "건설현장 보호구 착용 실시간 감지 시스템",
         size=28, color=TEXT)
add_pill(slide, 1.2, 4.35, 4.6, 0.55, "YOLO11 · ByteTrack · Flask")
add_line(slide, 1.2, 6.7, SLIDE_W - 1.2, 6.7)


# -------------------------------------
# 02. 목차
# -------------------------------------

slide = prs.slides.add_slide(BLANK)
set_background(slide)

add_text(slide, 0.8, 0.6, 5, 0.45, PROJECT_LABEL, size=22, bold=True, color=RED)
add_text(slide, 0.8, 1.02, 5, 0.7, "CONTENTS", size=38, bold=True, color=RED)

contents = [
    "개요",
    "프로젝트 배경 및 필요성",
    "데이터셋",
    "개발환경 및 툴",
    "시스템 구조 및 판정 로직",
    "모델 설명 및 성능 비교",
    "평가 매트릭스",
    "문제점 및 해결책",
    "시연 결과",
    "한계 분석 및 향후 개선",
]

y = 0.55
for i, item in enumerate(contents, start=1):
    add_pill(slide, 6.2, y + 0.06, 0.75, 0.42, f"{i:02d}", size=22)
    add_text(slide, 7.15, y, 5.5, 0.55, item, size=24, color=DARK,
             anchor=MSO_ANCHOR.MIDDLE)
    add_line(slide, 7.15, y + 0.6, 12.6, y + 0.6, color=RGBColor(0xF0, 0xB4, 0xB0))
    y += 0.63


# -------------------------------------
# 03. 개요
# -------------------------------------

slide = new_slide("개요")

slide.shapes.add_picture(
    str(ASSET_DIR / "construction_63.jpg"),
    Inches(0.6), Inches(1.85), width=Inches(6.4)
)
add_text(slide, 0.6, 5.55, 6.4, 0.5, "실제 분석 결과 화면", size=22, color=GRAY,
         align=PP_ALIGN.CENTER)

add_text(slide, 7.4, 1.85, 5.4, 1.2, "작업자별 보호구 착용\n실시간 자동 판정",
         size=30, bold=True, color=DARK)
add_text(slide, 7.4, 3.2, 5.4, 1.2, [
    "CCTV · 웹캠 영상 입력",
    "안전모 · 안전조끼 착용 판정",
    "위험 작업자 카카오톡 알림",
], size=22, color=TEXT)

features = [("01", "탐지", "YOLO11"), ("02", "추적", "ByteTrack"), ("03", "알림", "카카오톡")]
for i, (num, title, desc) in enumerate(features):
    x = 7.4 + i * 1.85
    add_pill(slide, x + 0.35, 4.75, 0.9, 0.42, num)
    add_text(slide, x, 5.25, 1.6, 0.45, title, size=24, bold=True, color=DARK,
             align=PP_ALIGN.CENTER)
    add_text(slide, x - 0.1, 5.72, 1.8, 0.45, desc, size=22, color=GRAY,
             align=PP_ALIGN.CENTER)


# -------------------------------------
# 04. 프로젝트 배경 및 필요성
# -------------------------------------

slide = new_slide("프로젝트 배경 및 필요성")

add_text(slide, 0.8, 1.9, 2.8, 0.5, "산재 사고사망자", size=22, color=DARK,
         align=PP_ALIGN.CENTER)
add_text(slide, 0.8, 2.4, 2.8, 0.8, "827명", size=38, bold=True, color=RED,
         align=PP_ALIGN.CENTER)
add_text(slide, 3.7, 1.9, 2.8, 0.5, "건설업 비중", size=22, color=DARK,
         align=PP_ALIGN.CENTER)
add_text(slide, 3.7, 2.4, 2.8, 0.8, "39.7%", size=38, bold=True, color=RED,
         align=PP_ALIGN.CENTER)

add_text(slide, 0.8, 3.5, 5.7, 1.4, [
    "사고사망 1위 업종 → 건설업",
    "추락 · 낙하 사고 → 보호구가 1차 방어선",
], size=22, color=TEXT)
add_text(slide, 0.8, 6.35, 6, 0.5, "출처: 고용노동부 2024 산업재해 현황",
         size=22, color=GRAY)

add_rect(slide, 7.0, 1.85, 5.73, 4.85, fill=WHITE, line=LINE)
add_text(slide, 7.3, 2.0, 5.2, 0.55, "필요성", size=26, bold=True, color=RED)

needs = [
    "육안 감시 → 동시 확인 한계",
    "인력 부족 → 상시 감시 불가",
    "중대재해처벌법 → 예방 의무 강화",
    "기존 CCTV → 추가 장비 불필요",
]
y = 2.75
for need in needs:
    add_text(slide, 7.3, y, 0.4, 0.5, "✔", size=22, bold=True, color=RED)
    add_text(slide, 7.75, y, 4.85, 0.9, need, size=22, color=DARK)
    y += 0.95


# -------------------------------------
# 05. 데이터셋
# -------------------------------------

slide = new_slide("데이터셋")

dataset_rows = [
    ["데이터셋", "용도", "이미지", "클래스"],
    ["Construction Safety (RF100)", "안전모 평가 · 통합 모델", "1,206장", "5종"],
    ["Safety Vest Detection", "안전조끼 학습", "3,894장", "vest / no-vest"],
    ["Hardhat 정제셋 (Colab)", "안전모 학습", "-", "Hardhat / NO"],
    ["자체 평가셋 (현장 영상)", "사람 탐지 비교", "22장", "person"],
]
add_table(slide, 0.6, 1.8, 12.13, dataset_rows,
          col_widths=[4.3, 3.6, 1.6, 2.63], row_h=0.66)

add_rect(slide, 0.6, 5.4, 12.13, 1.35, fill=BOX)
add_text(slide, 0.85, 5.5, 11.7, 1.2, [
    "Roboflow 공개 데이터 (CC BY 4.0) · YOLO 포맷 · 640×640",
    "Safety Vest 분할 → train 2,726 · valid 778 · test 390",
], size=22, color=DARK, anchor=MSO_ANCHOR.MIDDLE)


# -------------------------------------
# 06. 개발환경 및 툴
# -------------------------------------

slide = new_slide("개발환경 및 툴")

tools = [
    ("언어 · 프레임워크", "Python 3.12 · PyTorch"),
    ("객체 탐지", "YOLO11 (n / s / m)"),
    ("객체 추적", "ByteTrack · BoT-SORT"),
    ("영상 처리", "OpenCV · FFmpeg"),
    ("웹 서비스", "Flask · HTML / JS"),
    ("알림", "Kakao API · OAuth"),
]
for i, (title, desc) in enumerate(tools):
    col, row = i % 3, i // 3
    x = 0.6 + col * 4.1
    y = 1.85 + row * 1.85
    add_rect(slide, x, y, 3.9, 1.6, fill=BOX)
    add_rect(slide, x, y, 0.12, 1.6, fill=RED)
    add_text(slide, x + 0.3, y + 0.2, 3.5, 0.5, title, size=24, bold=True, color=DARK)
    add_text(slide, x + 0.3, y + 0.8, 3.5, 0.6, desc, size=22, color=TEXT)

add_text(slide, 0.6, 5.75, 12.1, 0.5, [
    ("GPU  NVIDIA RTX 3060 (로컬)  ·  Google Colab (안전모 학습)", {"bold": True}),
], size=22, color=DARK, align=PP_ALIGN.CENTER)


# -------------------------------------
# 07. 시스템 구조
# -------------------------------------

slide = new_slide("시스템 구조")

steps = [
    ("01", "영상 입력", "업로드 영상\n웹캠"),
    ("02", "사람 탐지", "YOLO11s\n+ ByteTrack"),
    ("03", "보호구 탐지", "안전모 11s\n안전조끼 11n"),
    ("04", "매칭 · 판정", "1:1 매칭\n5프레임 다수결"),
    ("05", "결과 · 알림", "H.264 영상\n카카오톡"),
]
add_line(slide, 1.6, 2.55, 11.7, 2.55, color=LINE, width=2)

for i, (num, title, desc) in enumerate(steps):
    cx = 1.6 + i * 2.525
    add_circle(slide, cx - 0.45, 2.1, 0.9, num, size=24,
               fill=RED if i in (1, 3) else WHITE,
               color=WHITE if i in (1, 3) else RED)
    if i not in (1, 3):
        slide.shapes[-1].line.color.rgb = RED
        slide.shapes[-1].line.width = Pt(2)
    add_text(slide, cx - 1.2, 3.2, 2.4, 0.5, title, size=24, bold=True, color=DARK,
             align=PP_ALIGN.CENTER)
    add_text(slide, cx - 1.2, 3.8, 2.4, 1.0, desc, size=22, color=GRAY,
             align=PP_ALIGN.CENTER)

add_rect(slide, 0.6, 5.3, 12.13, 1.4, fill=BOX)
add_text(slide, 0.85, 5.35, 11.7, 1.3, [
    "프레임 단위 3모델 추론 → 작업자 ID별 상태 누적",
    "웹 업로드 분석 · 웹캠 실시간 분석 2가지 모드",
], size=22, color=DARK, anchor=MSO_ANCHOR.MIDDLE)


# -------------------------------------
# 08. 핵심 판정 로직
# -------------------------------------

slide = new_slide("핵심 판정 로직")

# 작업자 영역 도식
px, py, pw, ph = 1.2, 1.9, 2.4, 4.6
add_rect(slide, px, py, pw, ph, fill=WHITE, line=DARK)
head = add_rect(slide, px, py, pw, ph * 0.40, fill=RED_LIGHT)
head.fill.transparency = 0.2
torso = add_rect(slide, px + 0.25, py + ph * 0.15, pw - 0.5, ph * 0.60, fill=BOX)
torso.line.color.rgb = GRAY
torso.line.dash_style = 4
torso.fill.background()

add_text(slide, px + pw + 0.15, py + 0.2, 2.6, 0.9, [
    ("안전모 영역", {"bold": True, "color": RED}),
    "상단 40%",
], size=22)
add_text(slide, px + pw + 0.15, py + 2.3, 2.6, 0.9, [
    ("조끼 영역", {"bold": True, "color": DARK}),
    "15 ~ 75%",
], size=22)

# 매칭 점수
add_rect(slide, 6.4, 1.85, 6.33, 1.35, fill=BOX)
add_text(slide, 6.6, 1.9, 6.0, 1.25, [
    ("매칭 점수", {"bold": True, "color": RED}),
    "위치 적합도 × 0.7 + 신뢰도 × 0.3",
], size=22, color=DARK, anchor=MSO_ANCHOR.MIDDLE)

status_rows = [
    (STATUS_GREEN, "NORMAL", "안전모 · 조끼 모두 착용"),
    (STATUS_ORANGE, "WARNING", "1개 미착용"),
    (RED, "DANGER", "모두 미착용"),
    (STATUS_PURPLE, "UNCERTAIN", "판정 근거 부족"),
]
y = 3.45
for color, name, desc in status_rows:
    add_pill(slide, 6.4, y + 0.05, 2.3, 0.5, name, size=22, fill=color)
    add_text(slide, 8.9, y, 3.9, 0.6, desc, size=22, color=DARK,
             anchor=MSO_ANCHOR.MIDDLE)
    y += 0.8


# -------------------------------------
# 09. 모델 설명
# -------------------------------------

slide = new_slide("모델 설명")

models = [
    ("01", "사람 탐지", "YOLO11s", "COCO 사전학습\nperson만 사용", "추적 연동 · conf 0.10"),
    ("02", "안전모 탐지", "YOLO11s", "파인튜닝\nHardhat / NO", "conf 0.25"),
    ("03", "안전조끼 탐지", "YOLO11n", "파인튜닝\nvest / no-vest", "conf 0.25"),
]
for i, (num, title, arch, desc, opt) in enumerate(models):
    x = 0.6 + i * 4.1
    add_rect(slide, x, 1.85, 3.9, 4.1, fill=WHITE, line=LINE)
    add_circle(slide, x + 1.5, 2.05, 0.9, num, size=24)
    add_text(slide, x, 3.05, 3.9, 0.5, title, size=24, bold=True, color=DARK,
             align=PP_ALIGN.CENTER)
    add_text(slide, x, 3.6, 3.9, 0.55, arch, size=26, bold=True, color=RED,
             align=PP_ALIGN.CENTER)
    add_text(slide, x, 4.25, 3.9, 1.0, desc, size=22, color=TEXT,
             align=PP_ALIGN.CENTER)
    add_text(slide, x, 5.3, 3.9, 0.5, opt, size=22, color=GRAY,
             align=PP_ALIGN.CENTER)

add_text(slide, 0.6, 6.2, 12.13, 0.6,
         "분리형 3모델 구조 → 보호구별 독립 교체 · 개선 가능",
         size=24, bold=True, color=DARK, align=PP_ALIGN.CENTER)


# -------------------------------------
# 10. 모델 성능 비교 ① 사람 탐지
# -------------------------------------

slide = new_slide("모델 성능 비교 ① 사람 탐지")

chart_data = CategoryChartData()
chart_data.categories = [r["Model"] for r in person_results]
chart_data.add_series("mAP50-95", [round(float(r["mAP50-95"]), 3) for r in person_results])
chart_data.add_series("Recall", [round(float(r["Recall"]), 3) for r in person_results])

graphic = slide.shapes.add_chart(
    XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(1.65),
    Inches(7.0), Inches(4.75), chart_data
)
chart = graphic.chart
style_chart(chart)
chart.has_legend = True
chart.legend.position = XL_LEGEND_POSITION.TOP
chart.legend.include_in_layout = False
chart.value_axis.minimum_scale = 0.5
chart.value_axis.maximum_scale = 1.0
chart.value_axis.has_major_gridlines = True
chart.value_axis.major_gridlines.format.line.color.rgb = LINE
chart.value_axis.visible = False

plot = chart.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
plot.data_labels.number_format = "0.00"
plot.data_labels.number_format_is_linked = False
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END

for series, color in zip(plot.series, [RED, RGBColor(0xB5, 0xB5, 0xB5)]):
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = color

speed_text = "   ".join(
    f"{r['Model'][4:]} {float(r['Inference_ms']):.1f}ms" for r in person_results
)
add_text(slide, 0.6, 6.4, 7.0, 0.5, f"추론 속도  {speed_text}", size=22,
         color=GRAY, align=PP_ALIGN.CENTER)

add_pill(slide, 8.0, 1.95, 3.0, 0.55, "YOLO11s 채택")
add_text(slide, 8.0, 2.75, 4.8, 3.2, [
    ("mAP50-95  0.774", {"bold": True, "color": DARK}),
    "n 대비 +8.8%p",
    ("Recall  0.918 (최고)", {"bold": True, "color": DARK}),
    "작업자 미탐 최소화",
    ("추론 7.6ms", {"bold": True, "color": DARK}),
    "m 대비 2.3배 빠름",
], size=22, color=GRAY)
add_text(slide, 8.0, 6.4, 4.8, 0.5, "자체 평가셋 · imgsz 960", size=22, color=GRAY)


# -------------------------------------
# 11. 모델 성능 비교 ② 보호구 탐지
# -------------------------------------

slide = new_slide("모델 성능 비교 ② 보호구 탐지")

ppe_rows = [
    ["모델", "백본", "P", "R", "mAP50", "mAP50-95", "속도"],
    ["안전조끼 2클래스 ✔", "11n", "0.875", "0.853", "0.886", "0.553", "2.6ms"],
    ["안전조끼 2클래스", "11s", "0.868", "0.863", "0.894", "0.559", "5.4ms"],
    ["안전조끼 1클래스 (초기)", "11n", "0.884", "0.740", "0.837", "0.497", "-"],
    ["안전모 ✔", "11s", "0.646", "0.675", "0.585", "0.261", "4.8ms"],
    ["통합 PPE 5클래스", "11s", "0.758", "0.741", "0.753", "0.397", "4.6ms"],
]
add_table(slide, 0.6, 1.75, 12.13, ppe_rows,
          col_widths=[3.93, 1.1, 1.3, 1.3, 1.5, 1.7, 1.3],
          row_h=0.6, highlight_rows=(1, 4))

add_text(slide, 0.6, 5.5, 12.13, 1.4, [
    "조끼 11n → 11s 대비 mAP50 −0.8%p · 속도 2배 → 11n 채택",
    "통합 모델 no-vest mAP50 0.56 → 분리형 구조 유지",
    ("각 데이터셋 test 기준 · 초기 1클래스는 검증셋 기준", {"color": GRAY}),
], size=22, color=DARK, spacing=1.0)


# -------------------------------------
# 12. 평가 매트릭스 ① 지표 및 클래스별 성능
# -------------------------------------

slide = new_slide("평가 매트릭스 ① 클래스별 성능")

metrics = [
    ("Precision", "탐지 결과 중 정답 비율"),
    ("Recall", "실제 객체 중 탐지 비율"),
    ("mAP50", "IoU 0.5 기준 평균 정밀도"),
    ("mAP50-95", "IoU 0.5~0.95 평균"),
]
y = 1.8
for name, desc in metrics:
    add_rect(slide, 0.6, y, 4.9, 1.15, fill=BOX)
    add_text(slide, 0.8, y + 0.05, 4.6, 0.5, name, size=24, bold=True, color=RED)
    add_text(slide, 0.8, y + 0.55, 4.6, 0.5, desc, size=22, color=DARK)
    y += 1.27

class_names = ["person", "Hardhat", "vest", "no-vest", "NO-Hardhat"]
class_map50 = [0.952, 0.908, 0.921, 0.850, 0.261]

chart_data = CategoryChartData()
chart_data.categories = class_names
chart_data.add_series("mAP50", class_map50)

graphic = slide.shapes.add_chart(
    XL_CHART_TYPE.BAR_CLUSTERED, Inches(5.8), Inches(1.7),
    Inches(7.0), Inches(4.6), chart_data
)
chart = graphic.chart
style_chart(chart)
chart.has_legend = False
chart.value_axis.minimum_scale = 0
chart.value_axis.maximum_scale = 1.15
chart.value_axis.visible = False
chart.value_axis.has_major_gridlines = False
chart.category_axis.reverse_order = True
chart.category_axis.format.line.color.rgb = LINE

plot = chart.plots[0]
plot.gap_width = 50
plot.has_data_labels = True
plot.data_labels.number_format = "0.00"
plot.data_labels.number_format_is_linked = False
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END

for i, point in enumerate(plot.series[0].points):
    point.format.fill.solid()
    point.format.fill.fore_color.rgb = RED if class_names[i] == "NO-Hardhat" else RGBColor(0xB5, 0xB5, 0xB5)

add_text(slide, 5.8, 6.35, 7.0, 0.5, "최종 모델 test mAP50 · NO-Hardhat 최저",
         size=22, bold=True, color=RED, align=PP_ALIGN.CENTER)


# -------------------------------------
# 13. 평가 매트릭스 ② 학습 곡선 및 시스템 지표
# -------------------------------------

slide = new_slide("평가 매트릭스 ② 학습 곡선 · 시스템 지표")

epochs, map50, map5095 = load_training_curve("vest_yolo11n")

chart_data = XyChartData()
s1 = chart_data.add_series("mAP50")
s2 = chart_data.add_series("mAP50-95")
for e, a, b in zip(epochs, map50, map5095):
    s1.add_data_point(e, a)
    s2.add_data_point(e, b)

graphic = slide.shapes.add_chart(
    XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, Inches(0.5), Inches(1.65),
    Inches(7.2), Inches(4.75), chart_data
)
chart = graphic.chart
style_chart(chart)
chart.has_legend = True
chart.legend.position = XL_LEGEND_POSITION.TOP
chart.legend.include_in_layout = False
chart.value_axis.minimum_scale = 0
chart.value_axis.maximum_scale = 1.0
chart.value_axis.major_unit = 0.25
chart.value_axis.has_major_gridlines = True
chart.value_axis.major_gridlines.format.line.color.rgb = LINE
chart.value_axis.tick_labels.number_format = "0.0#"
chart.value_axis.tick_labels.number_format_is_linked = False
chart.category_axis.minimum_scale = 0
chart.category_axis.maximum_scale = 100
chart.category_axis.major_unit = 25
chart.category_axis.has_major_gridlines = False

for series, color in zip(chart.plots[0].series, [RED, GRAY]):
    series.format.line.color.rgb = color
    series.format.line.width = Pt(3)
    series.smooth = False

add_text(slide, 0.6, 6.4, 7.0, 0.5, "안전조끼 YOLO11n 학습 곡선 (epoch)",
         size=22, color=GRAY, align=PP_ALIGN.CENTER)

kpis = [
    ("40 FPS", "3모델 파이프라인 처리 속도"),
    ("−34%", "상태 깜빡임 감소 (89→59회)"),
    ("23%", "판정 불가 비율 → 개선 과제"),
]
y = 1.85
for value, desc in kpis:
    add_rect(slide, 8.0, y, 4.73, 1.45, fill=BOX)
    add_text(slide, 8.2, y + 0.08, 4.4, 0.65, value, size=38, bold=True, color=RED)
    add_text(slide, 8.2, y + 0.82, 4.4, 0.5, desc, size=22, color=DARK)
    y += 1.6


# -------------------------------------
# 14. 문제점 및 해결책 ① 모델
# -------------------------------------

slide = new_slide("문제점 및 해결책 ① 모델")

add_problem_rows(slide, [
    ("조끼 1클래스 모델\n미착용 판정 불가",
     "no-vest 포함 2클래스\n3,894장 재학습",
     "no-vest\nmAP50 0.85"),
    ("YOLO11n 사람 미탐\nRecall 0.861",
     "YOLO11s 교체\n낮은 conf + 추적 보완",
     "Recall\n0.918"),
    ("통합 5클래스 모델\n보호구 성능 저하",
     "보호구별 분리 모델\n독립 학습 · 교체",
     "no-vest mAP50\n0.56 → 0.85"),
])


# -------------------------------------
# 15. 문제점 및 해결책 ② 추적 · 판정
# -------------------------------------

slide = new_slide("문제점 및 해결책 ② 추적 · 판정")

add_problem_rows(slide, [
    ("작업자 ID 급증\n초기 설정 ID 39개",
     "추적 임계값 0.25 → 0.45\nBoT-SORT · ReID 비교",
     "ID 39 → 18\n(−54%)"),
    ("프레임별 판정 깜빡임",
     "작업자별 최근 5프레임\n다수결 안정화",
     "상태 전환\n89 → 59회"),
    ("보호구 중복 할당",
     "위치 70% + 신뢰도 30%\n점수 기반 1:1 매칭",
     "중복 할당\n0건"),
])


# -------------------------------------
# 16. 문제점 및 해결책 ③ 서비스
# -------------------------------------

slide = new_slide("문제점 및 해결책 ③ 서비스")

add_problem_rows(slide, [
    ("mp4v 결과 영상\n브라우저 재생 불가",
     "FFmpeg H.264 변환\nfaststart 적용",
     "웹 즉시\n재생"),
    ("위험 알림\n중복 · 폭주",
     "작업자별 60초 쿨다운\n백그라운드 스레드 발송",
     "중복 차단\n응답 지연 제거"),
    ("업로드 파일명\n충돌 · 경로 조작",
     "UUID 접두어\nsecure_filename 검증",
     "안전한\n파일 관리"),
])


# -------------------------------------
# 17. 시연 결과
# -------------------------------------

slide = new_slide("시연 결과")

demos = [
    ("cctv_48.jpg", "안전모 · 조끼 미착용 → DANGER"),
    ("workers_64.jpg", "안전모 미착용 → WARNING"),
]
for i, (filename, caption) in enumerate(demos):
    x = 0.6 + i * 6.2
    slide.shapes.add_picture(str(ASSET_DIR / filename), Inches(x), Inches(1.75),
                             width=Inches(5.93))
    add_text(slide, x, 5.2, 5.93, 0.5, caption, size=22, bold=True, color=DARK,
             align=PP_ALIGN.CENTER)

add_rect(slide, 0.6, 5.85, 12.13, 0.95, fill=BOX)
add_text(slide, 0.8, 5.85, 11.7, 0.95,
         "웹 업로드 분석  ·  웹캠 실시간 분석  ·  위험 시 카카오톡 알림",
         size=22, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE,
         align=PP_ALIGN.CENTER)


# -------------------------------------
# 18. 한계 분석 (기존 프로젝트 문제점)
# -------------------------------------

slide = new_slide("한계 분석")

limits = [
    ("안전모 미착용 취약", "NO-Hardhat 0.26\n학습 94개 · 1:22 불균형"),
    ("판정 불가 과다", "전체 판정 중 23%\n가림 · 원거리 · 측면"),
    ("ID 스위칭 잔존", "실제 7~8명 영상\nID 14개 생성"),
    ("고정 비율 영역 규칙", "숙임 · 앉음 · 겹침 시\n보호구 오매칭"),
    ("평가 신뢰성 부족", "사람 평가셋 22장\n단일 영상 기반"),
    ("서비스 구조 한계", "동기 분석 · 단일 세션\n결과 파일 무한 누적"),
]
for i, (title, desc) in enumerate(limits):
    col, row = i % 3, i // 3
    x = 0.6 + col * 4.1
    y = 1.8 + row * 2.5
    add_rect(slide, x, y, 3.9, 2.3, fill=BOX)
    add_pill(slide, x + 0.25, y + 0.22, 1.0, 0.42, f"{i + 1:02d}")
    add_text(slide, x + 0.25, y + 0.75, 3.5, 0.5, title, size=24, bold=True, color=DARK)
    add_text(slide, x + 0.25, y + 1.3, 3.5, 0.9, desc, size=22, color=TEXT)


# -------------------------------------
# 19. 향후 개선
# -------------------------------------

slide = new_slide("향후 개선")

roadmap = [
    ("단기", "인식 품질", [
        "no-helmet 데이터 보강",
        "Pose 기반 영역 추정",
        "평가셋 확장 · 재라벨",
    ]),
    ("중기", "성능 · 구조", [
        "ReID 추적 고도화",
        "TensorRT 경량화",
        "비동기 큐 · 스트리밍",
    ]),
    ("장기", "현장 확장", [
        "다중 CCTV (RTSP)",
        "위험구역 · 쓰러짐 감지",
        "관제 대시보드 · DB",
    ]),
]
for i, (term, theme, items) in enumerate(roadmap):
    x = 0.6 + i * 4.1
    add_pill(slide, x + 1.2, 1.8, 1.5, 0.5, term, size=24)
    add_text(slide, x, 2.4, 3.9, 0.5, theme, size=24, bold=True, color=DARK,
             align=PP_ALIGN.CENTER)
    add_text(slide, x + 1.6, 2.9, 0.7, 0.45, "▼", size=22, color=RED,
             align=PP_ALIGN.CENTER)
    add_rect(slide, x, 3.45, 3.9, 2.35, fill=BOX)
    add_text(slide, x + 0.25, 3.6, 3.5, 2.1,
             [f"· {item}" for item in items], size=22, color=DARK,
             anchor=MSO_ANCHOR.MIDDLE, spacing=1.2)

add_text(slide, 0.6, 6.1, 12.13, 0.6,
         "목표  NO-Hardhat mAP50 0.6↑  ·  판정 불가 10%↓  ·  ID 스위칭 최소화",
         size=22, bold=True, color=RED, align=PP_ALIGN.CENTER)


# -------------------------------------
# 20. 마무리
# -------------------------------------

slide = prs.slides.add_slide(BLANK)
set_background(slide, RGBColor(0x3A, 0x3A, 0x3A))

add_text(slide, 9.8, 0.5, 2.9, 0.45, DATE_TEXT, size=22, color=WHITE, align=PP_ALIGN.RIGHT)
add_text(slide, 0, 3.0, SLIDE_W, 0.8, "감사합니다", size=38, bold=True, color=WHITE,
         align=PP_ALIGN.CENTER)
add_pill(slide, SLIDE_W / 2 - 1.1, 4.0, 2.2, 0.5, "Q & A")
add_line(slide, 0.6, 6.7, SLIDE_W - 0.6, 6.7, color=RGBColor(0x60, 0x60, 0x60))


# =====================================
# 6. 저장
# =====================================

prs.save(OUTPUT_PATH)

print("슬라이드 수:", len(prs.slides))
print("저장 완료:", OUTPUT_PATH)
