from __future__ import annotations

from app.mock_catalog import extreme_mock_catalog
from app.schemas import BudgetBand, PlanCard, PlanExplanation, TaskConstraints


def select_scored_plans(
    candidates: list[PlanCard],
    constraints: TaskConstraints,
) -> tuple[PlanCard | None, PlanCard | None, PlanExplanation]:
    if not candidates:
        return None, None, PlanExplanation(
            main_reasons=["当前 mock 数据里还没有可用候选。"],
            fallback_tradeoffs=["暂时还没有可比较的备选方案。"],
        )

    scored_candidates: list[tuple[PlanCard, dict[str, int], int]] = []
    for candidate in candidates:
        breakdown = {
            "distance": _score_distance(candidate.total_distance_km),
            "budget": _score_budget(candidate.budget_band, constraints.budget_band.value),
            "audience_fit": _score_audience(candidate.target_group, constraints.audience.value),
            "route_fit": _score_route(candidate.route_fit_label),
            "origin_fit": _score_origin_fit(candidate, constraints),
            "risk": _score_risk(candidate),
            "time_fit": _score_time_fit(candidate, constraints),
            "booking_fit": _score_booking_fit(candidate),
        }
        candidate.origin_fit_score = float(breakdown["origin_fit"])
        scored_candidates.append((candidate, breakdown, sum(breakdown.values())))

    scored_candidates.sort(key=lambda item: item[2], reverse=True)

    main_pool = [item for item in scored_candidates if item[0].active_exception_rule_ids]
    main_plan, main_breakdown, _ = (main_pool or scored_candidates)[0]
    fallback_candidates = [item for item in scored_candidates if item[0].plan_id != main_plan.plan_id]
    fallback_entry = _select_fallback_entry(main_plan, fallback_candidates)
    fallback_plan = fallback_entry[0] if fallback_entry else None
    fallback_breakdown = fallback_entry[1] if fallback_entry else {}

    main_plan.reasons = _build_main_reasons(main_plan, main_breakdown)
    if fallback_plan is not None:
        fallback_plan.reasons = _build_fallback_tradeoffs(
            main_breakdown=main_breakdown,
            fallback_breakdown=fallback_breakdown,
            fallback_plan=fallback_plan,
        )

    explanation = PlanExplanation(
        main_reasons=main_plan.reasons[:3],
        fallback_tradeoffs=(
            fallback_plan.reasons[:2]
            if fallback_plan is not None
            else ["暂时还没有可比较的备选方案。"]
        ),
    )

    return main_plan, fallback_plan, explanation


def _score_distance(distance_km: float) -> int:
    if distance_km <= 2:
        return 30
    if distance_km <= 4:
        return 22
    if distance_km <= 6:
        return 14
    return 6


def _score_budget(candidate_budget_band: str, desired_budget_band: str) -> int:
    if candidate_budget_band == desired_budget_band:
        return 25
    if {candidate_budget_band, desired_budget_band} <= {BudgetBand.LOW.value, BudgetBand.MID.value}:
        return 14
    if {candidate_budget_band, desired_budget_band} <= {BudgetBand.MID.value, BudgetBand.MID_HIGH.value}:
        return 14
    return 6


def _score_audience(candidate_target_group: str, desired_audience: str) -> int:
    if candidate_target_group == desired_audience:
        return 30
    return 12


def _score_route(route_fit_label: str) -> int:
    if "同商圈顺路" in route_fit_label:
        return 15
    if "可接受" in route_fit_label:
        return 10
    lowered = route_fit_label.lower()
    if "same area" in lowered or "same-area" in lowered:
        return 15
    if "acceptable" in lowered:
        return 10
    return 5


def _score_origin_fit(candidate: PlanCard, constraints: TaskConstraints) -> int:
    origin_hint = (constraints.origin_hint or "").strip()
    if not origin_hint:
        return 6

    first_stop = candidate.stops[0] if candidate.stops else None
    if first_stop is None:
        return 4

    origin_lower = origin_hint.lower()
    first_area = (first_stop.area or "").lower()
    first_name = (first_stop.name or "").lower()

    if origin_lower and (origin_lower in first_area or origin_lower in first_name):
        return 18
    if any(token in origin_hint for token in ("目标商圈", "附近", "地铁", "沿线")):
        return 14 if candidate.total_distance_km <= 6 else 9
    if candidate.total_distance_km <= 4:
        return 12
    if candidate.total_distance_km <= 8:
        return 8
    return 4


def _score_risk(candidate: PlanCard) -> int:
    penalties = [
        _entity_risk_penalty(entity)
        for stop in candidate.stops
        if (entity := extreme_mock_catalog.get_entity(stop.entity_id or "")) is not None
    ]
    if not penalties:
        return 8

    total_penalty = sum(penalties)
    if total_penalty <= 14:
        return 18
    if total_penalty <= 28:
        return 12
    if total_penalty <= 44:
        return 7
    return 2


def _score_time_fit(candidate: PlanCard, constraints: TaskConstraints) -> int:
    if constraints.start_time_preference is None:
        return 6

    checked = 0
    matched = 0
    for stop in candidate.stops:
        entity = extreme_mock_catalog.get_entity(stop.entity_id or "")
        if entity is None:
            continue
        checked += 1
        if _entity_matches_start_time(entity, constraints.start_time_preference.value):
            matched += 1

    if checked == 0:
        return 4
    if matched == checked:
        return 12
    if matched >= max(1, checked - 1):
        return 8
    return 2


def _score_booking_fit(candidate: PlanCard) -> int:
    score = 8
    for stop in candidate.stops:
        entity = extreme_mock_catalog.get_entity(stop.entity_id or "")
        if entity is None:
            continue
        flags = entity.get("booking_flags") or {}
        if flags.get("requires_reservation") and flags.get("supports_online_hold"):
            score += 2
        if flags.get("high_risk_confirmation_needed"):
            score -= 5
    return max(0, min(score, 14))


def _select_fallback_entry(
    main_plan: PlanCard,
    scored_candidates: list[tuple[PlanCard, dict[str, int], int]],
) -> tuple[PlanCard, dict[str, int], int] | None:
    if not scored_candidates:
        return None

    for candidate, breakdown, total in scored_candidates:
        if not candidate.active_exception_rule_ids and _shared_stop_count(main_plan, candidate) <= 1:
            return candidate, breakdown, total
    for candidate, breakdown, total in scored_candidates:
        if _shared_stop_count(main_plan, candidate) <= 1:
            return candidate, breakdown, total
    return scored_candidates[0]


def _shared_stop_count(left: PlanCard, right: PlanCard) -> int:
    left_ids = {stop.entity_id for stop in left.stops if stop.entity_id}
    right_ids = {stop.entity_id for stop in right.stops if stop.entity_id}
    return len(left_ids & right_ids)


def _entity_risk_penalty(item: dict) -> int:
    severity_weight = {"critical": 8, "high": 5, "mid": 2, "low": 1}
    penalty = 0
    for trap in item.get("trap_details", []):
        penalty += severity_weight.get(str(trap.get("severity", "")).lower(), 2)

    flags = item.get("booking_flags") or {}
    if flags.get("high_risk_confirmation_needed"):
        penalty += 10
    if flags.get("requires_reservation") and not flags.get("supports_online_hold"):
        penalty += 6
    return penalty


def _entity_matches_start_time(entity: dict, start_time_value: str) -> bool:
    open_hours = entity.get("open_hours") or []
    if not open_hours:
        return True

    target_minutes = {
        "midday": 12 * 60,
        "afternoon": 15 * 60,
        "evening": 19 * 60,
        "late_night": 21 * 60 + 30,
    }.get(start_time_value)
    if target_minutes is None:
        return True

    for raw_window in open_hours:
        parsed = _parse_open_window(raw_window)
        if parsed is None:
            continue
        start_minutes, end_minutes = parsed
        if end_minutes < start_minutes:
            end_minutes += 24 * 60
            adjusted_target = target_minutes if target_minutes >= start_minutes else target_minutes + 24 * 60
        else:
            adjusted_target = target_minutes
        if start_minutes <= adjusted_target <= end_minutes:
            return True
    return False


def _parse_open_window(raw_window: str) -> tuple[int, int] | None:
    parts = raw_window.split("-")
    if len(parts) != 2:
        return None

    start = _parse_clock_to_minutes(parts[0])
    end = _parse_clock_to_minutes(parts[1])
    if start is None or end is None:
        return None
    return start, end


def _parse_clock_to_minutes(raw_value: str) -> int | None:
    pieces = raw_value.strip().split(":")
    if len(pieces) != 2 or not all(piece.isdigit() for piece in pieces):
        return None

    hour = int(pieces[0])
    minute = int(pieces[1])
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def _build_main_reasons(candidate: PlanCard, breakdown: dict[str, int]) -> list[str]:
    ordered = sorted(breakdown.items(), key=lambda item: item[1], reverse=True)
    reasons: list[str] = []
    for key, _ in ordered[:3]:
        if key == "distance":
            reasons.append(f"全程约 {candidate.total_distance_km} 公里，来回折返更少。")
        elif key == "budget":
            reasons.append(f"总花费约 {candidate.estimated_total_cost} 元，和当前预算更贴近。")
        elif key == "audience_fit":
            reasons.append(f"更贴合 {candidate.target_group} 这类同行人群的节奏。")
        elif key == "route_fit":
            reasons.append(f"路线衔接更顺：{candidate.route_fit_label}。")
        elif key == "origin_fit":
            if candidate.distance_scope == "origin_aware":
                reasons.append("已把出发地作为集合成本参考，优先减少绕路和集合压力。")
            else:
                reasons.append("未提供出发地，本次只按路线内动线判断距离。")
        elif key == "risk":
            reasons.append("综合隐藏风险和预订条件后，这版更稳。")
        elif key == "time_fit":
            reasons.append("营业时间和你希望的出发时段更匹配。")
        elif key == "booking_fit":
            reasons.append("线上锁位和下单条件更友好，执行阻力更小。")
    if not reasons:
        reasons.append("预算、距离和执行稳定性之间的整体平衡更好。")
    return reasons


def _build_fallback_tradeoffs(
    main_breakdown: dict[str, int],
    fallback_breakdown: dict[str, int],
    fallback_plan: PlanCard,
) -> list[str]:
    tradeoffs: list[str] = []

    if fallback_breakdown.get("budget", 0) < main_breakdown.get("budget", 0):
        tradeoffs.append(
            f"这版预算贴合度略弱，总花费大约 {fallback_plan.estimated_total_cost} 元。"
        )
    if fallback_breakdown.get("distance", 0) < main_breakdown.get("distance", 0):
        tradeoffs.append(
            f"这版路线内距离会更长一些，大约 {fallback_plan.total_distance_km} 公里。"
        )
    if fallback_breakdown.get("origin_fit", 0) < main_breakdown.get("origin_fit", 0):
        tradeoffs.append("这版对出发地或集合成本的照顾会弱一些。")
    if fallback_breakdown.get("audience_fit", 0) < main_breakdown.get("audience_fit", 0):
        tradeoffs.append("这版对当前同行人群的贴合度会稍弱一点。")
    if fallback_breakdown.get("risk", 0) < main_breakdown.get("risk", 0):
        tradeoffs.append("这版的隐藏风险和执行波动会略高一点。")

    if not tradeoffs:
        tradeoffs.append("这版保留了不同的路线形态，但综合分会略低一点。")

    return tradeoffs
