"""Person-level PPE matching and safety-state analysis for AI_Safety_Guard."""


def get_box_center(box):
    """Return the center (x, y) of an (x1, y1, x2, y2) box."""
    x1, y1, x2, y2 = box
    return ((x1 + x2) / 2, (y1 + y2) / 2)


def is_inside(point, region):
    """Return True when point (x, y) lies inside region (x1, y1, x2, y2)."""
    x, y = point
    x1, y1, x2, y2 = region
    return x1 <= x <= x2 and y1 <= y <= y2


def calculate_overlap_ratio(box_a, box_b):
    """Intersection area divided by area of box_a."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)

    intersection = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    return intersection / area_a if area_a > 0 else 0.0


def calculate_match_score(equipment_box, person_region):
    """Score how well an equipment box matches a person's head/torso region."""
    center_match = is_inside(get_box_center(equipment_box), person_region)
    overlap = calculate_overlap_ratio(equipment_box, person_region)

    if center_match:
        return max(overlap, 0.5)
    if overlap >= 0.30:
        return overlap
    return 0.0




def assign_unique_equipment(person_boxes, equipment_boxes, equipment_type):
    """
    작업자와 보호구를 1:1 매칭한다.
    위치 적합도와 탐지 신뢰도를 함께 고려한다.
    """

    if equipment_type not in {"helmet", "vest"}:
        raise ValueError("equipment_type은 helmet 또는 vest여야 합니다.")

    assignments = {i: [] for i in range(len(person_boxes))}
    candidates = []

    for person_idx, (person_box, _, _) in enumerate(person_boxes):
        px1, py1, px2, py2 = person_box
        person_h = py2 - py1

        if equipment_type == "helmet":
            person_region = (
                px1, py1,
                px2, py1 + person_h * 0.40
            )
        else:
            # 안전조끼는 상체 중심으로 매칭
            person_region = (
                px1, py1 + person_h * 0.15,
                px2, py1 + person_h * 0.75
            )

        for equipment_idx, (equipment_box, cls_id, conf) in enumerate(equipment_boxes):
            location_score = calculate_match_score(
                equipment_box,
                person_region
            )

            if location_score <= 0:
                continue

            # 위치 적합도 70%, 모델 신뢰도 30%
            total_score = (
                location_score * 0.7
                + conf * 0.3
            )

            candidates.append({
                "person_idx": person_idx,
                "equipment_idx": equipment_idx,
                "score": total_score,
                "location_score": location_score,
                "conf": conf,
                "cls_id": cls_id
            })

    # 종합 점수가 높은 후보부터 선택
    candidates.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    used_people = set()
    used_equipment = set()

    for candidate in candidates:
        person_idx = candidate["person_idx"]
        equipment_idx = candidate["equipment_idx"]

        if person_idx in used_people:
            continue

        if equipment_idx in used_equipment:
            continue

        assignments[person_idx].append(candidate)

        used_people.add(person_idx)
        used_equipment.add(equipment_idx)

    return assignments





def analyze_assigned_safety(
    helmet_assignment,
    vest_assignment,
    helmet_names,
    vest_names
):
    """
    작업자별 안전모 및 안전조끼 착용 상태 판정
    """

    helmet_status = "UNKNOWN"
    vest_status = "UNKNOWN"

    # 1. 안전모 판정
    if helmet_assignment:
        helmet = helmet_assignment[0]

        class_name = (
            str(helmet_names[helmet["cls_id"]])
            .lower()
            .replace("_", "-")
            .replace(" ", "-")
        )

        if "no-hardhat" in class_name or "no-helmet" in class_name:
            helmet_status = "NOT_WORN"

        elif "hardhat" in class_name or "helmet" in class_name:
            helmet_status = "WORN"

    # 2. 안전조끼 판정
    if vest_assignment:
        vest = vest_assignment[0]

        class_name = (
            str(vest_names[vest["cls_id"]])
            .lower()
            .replace("_", "-")
            .replace(" ", "-")
        )

        # 미착용을 먼저 검사해야 함
        if "no-vest" in class_name:
            vest_status = "NOT_WORN"

        elif "vest" in class_name:
            vest_status = "WORN"

    # 3. 최종 안전 상태
    if helmet_status == "NOT_WORN" and vest_status == "NOT_WORN":
        final_status = "DANGER"

    elif helmet_status == "NOT_WORN" or vest_status == "NOT_WORN":
        final_status = "WARNING"

    elif helmet_status == "WORN" and vest_status == "WORN":
        final_status = "NORMAL"

    else:
        final_status = "UNCERTAIN"

    return {
        "helmet": helmet_status,
        "vest": vest_status,
        "status": final_status
    }

