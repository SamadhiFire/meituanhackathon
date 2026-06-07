from __future__ import annotations

import re
from datetime import UTC, datetime

from app.llm_runtime import llm_runtime
from app.schemas import (
    Audience,
    BudgetBand,
    ClarificationOption,
    ClarificationQuestion,
    ConflictFlag,
    ConstraintChange,
    ConstraintExtractionResult,
    DurationPreference,
    IndoorPreference,
    MergePolicyResult,
    PlanFocus,
    RouteDecision,
    RouteType,
    ScheduleDecision,
    SchedulerStage,
    StartTimePreference,
    TaskConstraints,
    TaskState,
)


AUDIENCE_QUESTION_ID = "audience_preference"
PARTY_SIZE_QUESTION_ID = "party_size_preference"
DURATION_QUESTION_ID = "duration_preference"
START_TIME_QUESTION_ID = "start_time_preference"
PLAN_FOCUS_QUESTION_ID = "plan_focus_preference"
BUDGET_QUESTION_ID = "budget_preference"
INDOOR_QUESTION_ID = "indoor_preference"
ORIGIN_QUESTION_ID = "origin_preference"
MANUAL_CONFIRM_QUESTION_ID = "manual_confirmation_guard"
QUICK_PLAN_SKIP_VALUE = "skip"

DEFAULT_ASSUMPTIONS = {
    "audience": Audience.FRIENDS,
    "start_time_preference": StartTimePreference.EVENING,
    "budget_band": BudgetBand.MID,
    "indoor_preference": IndoorPreference.NO_PREFERENCE,
}


def extract_constraints_patch(
    text: str,
    pending_question_id: str | None = None,
    current_constraints: TaskConstraints | None = None,
    enable_llm: bool = True,
) -> ConstraintExtractionResult:
    lowered = text.strip().lower()
    patch = TaskConstraints()
    recognized_fields: list[str] = []
    question_to_field = {
        AUDIENCE_QUESTION_ID: "audience",
        PARTY_SIZE_QUESTION_ID: "party_size",
        DURATION_QUESTION_ID: "duration_preference",
        START_TIME_QUESTION_ID: "start_time_preference",
        PLAN_FOCUS_QUESTION_ID: "plan_focus",
        BUDGET_QUESTION_ID: "budget_band",
        INDOOR_QUESTION_ID: "indoor_preference",
        ORIGIN_QUESTION_ID: "origin_hint",
    }
    strict_single_field_mode = pending_question_id in question_to_field

    if pending_question_id == AUDIENCE_QUESTION_ID:
        audience = _parse_audience(lowered, text)
        if audience is not None:
            patch.audience = audience
            recognized_fields.append("audience")

    if pending_question_id == PARTY_SIZE_QUESTION_ID:
        party_size = _parse_party_size(text)
        if party_size is not None:
            patch.party_size = party_size
            recognized_fields.append("party_size")

    if pending_question_id == DURATION_QUESTION_ID:
        duration_preference = _parse_duration_preference(lowered, text)
        if duration_preference is not None:
            patch.duration_preference = duration_preference
            recognized_fields.append("duration_preference")

    if pending_question_id == START_TIME_QUESTION_ID:
        start_time_preference = _parse_start_time_preference(lowered, text)
        if start_time_preference is not None:
            patch.start_time_preference = start_time_preference
            recognized_fields.append("start_time_preference")

    if pending_question_id == PLAN_FOCUS_QUESTION_ID:
        plan_focus = _parse_plan_focus(lowered, text)
        if plan_focus is not None:
            patch.plan_focus = plan_focus
            recognized_fields.append("plan_focus")

    if pending_question_id == BUDGET_QUESTION_ID:
        budget_band = _parse_budget_band(lowered, text)
        if budget_band is not None:
            patch.budget_band = budget_band
            recognized_fields.append("budget_band")

    if pending_question_id == INDOOR_QUESTION_ID:
        indoor_preference = _parse_indoor_preference(lowered, text)
        if indoor_preference is not None:
            patch.indoor_preference = indoor_preference
            recognized_fields.append("indoor_preference")

    if not strict_single_field_mode and patch.audience is None:
        audience = _parse_audience(lowered, text)
        if audience is not None:
            patch.audience = audience
            recognized_fields.append("audience")

    if not strict_single_field_mode and patch.party_size is None:
        party_size = _parse_party_size(text)
        if party_size is not None:
            patch.party_size = party_size
            recognized_fields.append("party_size")

    if not strict_single_field_mode and patch.duration_preference is None:
        duration_preference = _parse_duration_preference(lowered, text)
        if duration_preference is not None:
            patch.duration_preference = duration_preference
            recognized_fields.append("duration_preference")

    if not strict_single_field_mode and patch.start_time_preference is None:
        start_time_preference = _parse_start_time_preference(lowered, text)
        if start_time_preference is not None:
            patch.start_time_preference = start_time_preference
            recognized_fields.append("start_time_preference")

    if not strict_single_field_mode and patch.plan_focus is None:
        plan_focus = _parse_plan_focus(lowered, text)
        if plan_focus is not None:
            patch.plan_focus = plan_focus
            recognized_fields.append("plan_focus")

    if not strict_single_field_mode and patch.budget_band is None:
        budget_band = _parse_budget_band(lowered, text)
        if budget_band is not None:
            patch.budget_band = budget_band
            recognized_fields.append("budget_band")

    if not strict_single_field_mode:
        indoor_preference = _parse_indoor_preference(lowered, text)
        if indoor_preference is not None:
            patch.indoor_preference = indoor_preference
            recognized_fields.append("indoor_preference")

    if pending_question_id == ORIGIN_QUESTION_ID or not strict_single_field_mode:
        origin_hint = _parse_origin_hint(text)
        if origin_hint is not None:
            patch.origin_hint = origin_hint
            recognized_fields.append("origin_hint")

    result = ConstraintExtractionResult(
        patch=patch,
        recognized_fields=list(dict.fromkeys(recognized_fields)),
    )

    if _has_ambiguous_party_size(text):
        result.patch.party_size = None
        result.recognized_fields = [
            field_name for field_name in result.recognized_fields if field_name != "party_size"
        ]

    if not enable_llm or lowered == QUICK_PLAN_SKIP_VALUE:
        return result

    llm_result = llm_runtime.extract_constraints(
        text=text,
        pending_question_id=pending_question_id,
        current_constraints=current_constraints,
    )
    if llm_result is None:
        return result

    llm_allowed_fields = (
        {question_to_field[pending_question_id]}
        if pending_question_id in question_to_field
        else None
    )
    for field_name in (
        "audience",
        "party_size",
        "duration_preference",
        "start_time_preference",
        "plan_focus",
        "budget_band",
        "indoor_preference",
        "origin_hint",
    ):
        if llm_allowed_fields is not None and field_name not in llm_allowed_fields:
            continue
        if getattr(result.patch, field_name) is None and getattr(llm_result.patch, field_name) is not None:
            setattr(result.patch, field_name, getattr(llm_result.patch, field_name))
            result.recognized_fields.append(field_name)

    if _has_ambiguous_party_size(text):
        result.patch.party_size = None
        result.recognized_fields = [
            field_name for field_name in result.recognized_fields if field_name != "party_size"
        ]

    result.recognized_fields = list(dict.fromkeys(result.recognized_fields))
    return result


def merge_constraints_v2(
    task_state: TaskState,
    latest_user_patch: TaskConstraints,
) -> MergePolicyResult:
    merged = task_state.constraints.model_copy(deep=True)
    conflict_flags: list[ConflictFlag] = []
    change_history: list[ConstraintChange] = []

    for field_name in (
        "audience",
        "party_size",
        "duration_preference",
        "start_time_preference",
        "plan_focus",
        "budget_band",
        "indoor_preference",
        "origin_hint",
    ):
        new_value = getattr(latest_user_patch, field_name)
        if new_value is None:
            continue

        current_value = getattr(task_state.constraints, field_name)
        confirmed_value = getattr(task_state.confirmed_constraints, field_name)

        if confirmed_value is not None and current_value is not None and confirmed_value != new_value:
            conflict_flags.append(
                ConflictFlag(
                    field=field_name,
                    old_value=_enum_value(confirmed_value),
                    new_value=_enum_value(new_value),
                    reason="新输入与已确认约束发生冲突，系统先按最新表达覆盖。",
                    requires_clarification=field_name in {"audience", "party_size"},
                )
            )

        if current_value != new_value:
            change_history.append(
                ConstraintChange(
                    field=field_name,
                    old_value=_enum_value(current_value),
                    new_value=_enum_value(new_value),
                    source="latest_user_expression",
                    timestamp=datetime.now(UTC).isoformat(),
                )
            )

        setattr(merged, field_name, new_value)

    needs_clarification = any(flag.requires_clarification for flag in conflict_flags)
    return MergePolicyResult(
        merged=merged,
        conflict_flags=conflict_flags,
        change_history=change_history,
        needs_clarification=needs_clarification,
    )


def decide_schedule(
    route_decision: RouteDecision,
    task_state: TaskState,
    pending_question_id: str | None,
    extracted_constraints: ConstraintExtractionResult,
    skip_requested: bool,
    clarification_answer_text: str,
) -> ScheduleDecision:
    if route_decision.route_type == RouteType.PAUSE_REQUEST:
        return ScheduleDecision(
            stage=SchedulerStage.EXECUTE_GATE,
            reason="User explicitly asked to pause the current task.",
        )

    if route_decision.route_type == RouteType.EXPLAIN_REQUEST:
        return ScheduleDecision(
            stage=SchedulerStage.EXPLAIN,
            reason="User is asking for an explanation only.",
        )

    if route_decision.route_type == RouteType.CONFIRM_EXECUTION:
        return ScheduleDecision(
            stage=SchedulerStage.EXECUTE_GATE,
            reason="User explicitly confirmed execution.",
        )

    if route_decision.route_type == RouteType.PARTIAL_CONFIRMATION:
        return ScheduleDecision(
            stage=SchedulerStage.PLAN,
            reason="User requested a partial replan.",
        )

    if route_decision.route_type == RouteType.RESUME_TASK and task_state.main_plan is not None:
        return ScheduleDecision(
            stage=SchedulerStage.EXECUTE_GATE,
            reason="User wants to resume the existing task.",
        )

    if pending_question_id == MANUAL_CONFIRM_QUESTION_ID:
        if _is_manual_execute_answer(clarification_answer_text):
            return ScheduleDecision(
                stage=SchedulerStage.EXECUTE_GATE,
                reason="Manual confirmation resolved to execute.",
            )
        if _is_manual_refine_answer(clarification_answer_text):
            return ScheduleDecision(
                stage=SchedulerStage.PLAN,
                reason="Manual confirmation resolved to continue planning.",
            )
        return ScheduleDecision(
            stage=SchedulerStage.CLARIFY,
            reason="Manual confirmation answer is still ambiguous.",
            blocking_question_id=MANUAL_CONFIRM_QUESTION_ID,
        )

    if task_state.conflict_flags and any(flag.requires_clarification for flag in task_state.conflict_flags):
        return ScheduleDecision(
            stage=SchedulerStage.CLARIFY,
            reason="A confirmed constraint was overwritten and needs clarification.",
            blocking_question_id=AUDIENCE_QUESTION_ID,
        )

    question_to_field = {
        AUDIENCE_QUESTION_ID: "audience",
        PARTY_SIZE_QUESTION_ID: "party_size",
        DURATION_QUESTION_ID: "duration_preference",
        START_TIME_QUESTION_ID: "start_time_preference",
        PLAN_FOCUS_QUESTION_ID: "plan_focus",
        BUDGET_QUESTION_ID: "budget_band",
        INDOOR_QUESTION_ID: "indoor_preference",
        ORIGIN_QUESTION_ID: "origin_hint",
    }
    if pending_question_id in question_to_field:
        expected_field = question_to_field[pending_question_id]
        if expected_field not in extracted_constraints.recognized_fields:
            if skip_requested or task_state.clarification_count >= 2:
                return ScheduleDecision(
                    stage=SchedulerStage.PLAN,
                    reason="Repeated clarification stayed unresolved, fallback to quick plan.",
                    needs_quick_plan=True,
                )
            return ScheduleDecision(
                stage=SchedulerStage.CLARIFY,
                reason="The latest answer still did not resolve the requested clarification.",
                blocking_question_id=pending_question_id,
            )

    if task_state.main_plan is None:
        next_question_id = _next_required_question(
            task_state.constraints,
            origin_clarification_skipped=task_state.origin_clarification_skipped,
        )
        if next_question_id is not None:
            if skip_requested and next_question_id != PARTY_SIZE_QUESTION_ID:
                return ScheduleDecision(
                    stage=SchedulerStage.PLAN,
                    reason="User asked for a quick plan before all core constraints were collected.",
                    needs_quick_plan=True,
                )
            return ScheduleDecision(
                stage=SchedulerStage.CLARIFY,
                reason="Need more core trip context before generating a real plan.",
                blocking_question_id=next_question_id,
            )

    return ScheduleDecision(
        stage=SchedulerStage.PLAN,
        reason="Current constraints are sufficient for planning.",
    )


def build_clarification_question(question_id: str) -> ClarificationQuestion:
    if question_id == PARTY_SIZE_QUESTION_ID:
        return ClarificationQuestion(
            question_id=PARTY_SIZE_QUESTION_ID,
            title="这次准确几个人一起？",
            prompt="人数会影响订位、订票和 AA 分摊；如果列表里没有合适数字，直接在输入框回复准确人数，比如“5人”或“6人，含1个小孩”。",
            options=[
                ClarificationOption(id="party_2", label="2 人", value="2"),
                ClarificationOption(id="party_3", label="3 人", value="3"),
                ClarificationOption(id="party_4", label="4 人", value="4"),
                ClarificationOption(id="party_5", label="5 人", value="5"),
            ],
            allow_skip=False,
        )

    if question_id == AUDIENCE_QUESTION_ID:
        return ClarificationQuestion(
            question_id=AUDIENCE_QUESTION_ID,
            title="这次主要和谁一起出去？",
            prompt="同行人决定了整体氛围和适合的路线，我先把场景锁定住。",
            options=[
                ClarificationOption(id="family", label="家人 / 亲子", value="family"),
                ClarificationOption(id="friends", label="朋友聚会", value="friends"),
                ClarificationOption(id="couple", label="情侣 / 约会", value="couple"),
            ],
            allow_skip=True,
        )

    if question_id == PARTY_SIZE_QUESTION_ID:
        return ClarificationQuestion(
            question_id=PARTY_SIZE_QUESTION_ID,
            title="这次准确几个人一起？",
            prompt="人数会影响订位、订票和 AA 分摊；如果有老人或小孩，也可以一起说出来。",
            options=[
                ClarificationOption(id="party_1", label="1 人", value="1"),
                ClarificationOption(id="party_2", label="2 人", value="2"),
                ClarificationOption(id="party_3", label="3 人", value="3"),
                ClarificationOption(id="party_4", label="4 人", value="4"),
            ],
            allow_skip=False,
        )

    if question_id == DURATION_QUESTION_ID:
        return ClarificationQuestion(
            question_id=DURATION_QUESTION_ID,
            title="这次大概想安排多久？",
            prompt="我会根据时长判断是做紧凑局、半天局，还是夜场方案。",
            options=[
                ClarificationOption(id="duration_short", label="2-3 小时", value=DurationPreference.SHORT.value),
                ClarificationOption(id="duration_half_day", label="半天", value=DurationPreference.HALF_DAY.value),
                ClarificationOption(id="duration_full_day", label="一整天", value=DurationPreference.FULL_DAY.value),
                ClarificationOption(id="duration_night", label="晚上到深夜", value=DurationPreference.NIGHT.value),
            ],
            allow_skip=True,
        )

    if question_id == START_TIME_QUESTION_ID:
        return ClarificationQuestion(
            question_id=START_TIME_QUESTION_ID,
            title="大概几点开始比较合适？",
            prompt="开始时间会影响能订到的场次、适合的餐段，以及后面路线怎么接。",
            options=[
                ClarificationOption(id="start_midday", label="中午前后 11:00-13:00", value=StartTimePreference.MIDDAY.value),
                ClarificationOption(id="start_afternoon", label="下午 14:00-17:00", value=StartTimePreference.AFTERNOON.value),
                ClarificationOption(id="start_evening", label="傍晚 18:00-20:00", value=StartTimePreference.EVENING.value),
                ClarificationOption(id="start_late_night", label="晚上 20:30 以后", value=StartTimePreference.LATE_NIGHT.value),
            ],
            allow_skip=True,
        )

    if question_id == PLAN_FOCUS_QUESTION_ID:
        return ClarificationQuestion(
            question_id=PLAN_FOCUS_QUESTION_ID,
            title="这次更想偏哪种体验？",
            prompt="同样是吃住行游购娱，偏好方向不一样，最终筛到的 bundle 会完全不同。",
            options=[
                ClarificationOption(id="focus_eat_chat", label="吃饭聊天 + 轻松逛逛", value=PlanFocus.EAT_CHAT.value),
                ClarificationOption(id="focus_art_culture", label="看展逛馆 / 文艺一点", value=PlanFocus.ART_CULTURE.value),
                ClarificationOption(id="focus_indoor_play", label="密室 / KTV / 桌游这类室内玩", value=PlanFocus.INDOOR_PLAY.value),
                ClarificationOption(id="focus_walk_shop", label="散步逛街 / 城市漫步", value=PlanFocus.WALK_AND_SHOP.value),
            ],
            allow_skip=True,
        )

    if question_id == INDOOR_QUESTION_ID:
        return ClarificationQuestion(
            question_id=INDOOR_QUESTION_ID,
            title="这次更偏室内还是户外？",
            prompt="我会按天气、路程和场次稳定性筛掉不合适的候选，避免推荐看起来好但实际难落地的路线。",
            options=[
                ClarificationOption(id="indoor", label="室内优先", value=IndoorPreference.INDOOR.value),
                ClarificationOption(id="outdoor", label="户外优先", value=IndoorPreference.OUTDOOR.value),
                ClarificationOption(id="no_preference", label="都可以", value=IndoorPreference.NO_PREFERENCE.value),
            ],
            allow_skip=True,
        )

    if question_id == BUDGET_QUESTION_ID:
        return ClarificationQuestion(
            question_id=BUDGET_QUESTION_ID,
            title="再补一个人均预算",
            prompt="选一个大致的人均区间，我就能把主方案和备选方案一起排出来。",
            options=[
                ClarificationOption(id="low", label="人均 50-100 元", value="low"),
                ClarificationOption(id="mid", label="人均 100-200 元", value="mid"),
                ClarificationOption(id="mid_high", label="人均 200 元以上 / 不限", value="mid_high"),
            ],
            allow_skip=True,
        )

    if question_id == ORIGIN_QUESTION_ID:
        return ClarificationQuestion(
            question_id=ORIGIN_QUESTION_ID,
            title="你们大概从哪里出发？",
            prompt="可以说商圈、地铁站、学校或公司附近；不需要精确定位，我会用它判断集合成本。",
            options=[
                ClarificationOption(id="origin_nearby", label="都在目标商圈附近", value="都在目标商圈附近"),
                ClarificationOption(id="origin_subway", label="从地铁沿线出发", value="从地铁沿线出发"),
                ClarificationOption(id="origin_skip", label="先跳过", value=QUICK_PLAN_SKIP_VALUE),
            ],
            allow_skip=True,
        )

    return ClarificationQuestion(
        question_id=MANUAL_CONFIRM_QUESTION_ID,
        title="先确认一下你的真实意图",
        prompt="这句话存在高风险歧义，你是想确认执行，还是继续补充条件？",
        options=[
            ClarificationOption(id="keep_planning", label="继续补充条件", value="继续补充条件"),
            ClarificationOption(id="confirm_execution", label="我要确认执行", value="确认执行"),
            ClarificationOption(id="partial_change", label="只改一部分", value="只改一部分"),
        ],
        allow_skip=False,
    )


def apply_default_constraints(constraints: TaskConstraints) -> tuple[TaskConstraints, list[str]]:
    resolved = constraints.model_copy(deep=True)
    assumptions: list[str] = []

    if resolved.audience is None:
        resolved.audience = DEFAULT_ASSUMPTIONS["audience"]
        assumptions.append("audience=friends")

    if resolved.start_time_preference is None:
        resolved.start_time_preference = DEFAULT_ASSUMPTIONS["start_time_preference"]
        assumptions.append("start_time_preference=evening")

    if resolved.budget_band is None:
        resolved.budget_band = DEFAULT_ASSUMPTIONS["budget_band"]
        assumptions.append("budget_band=mid")

    if resolved.indoor_preference is None:
        resolved.indoor_preference = DEFAULT_ASSUMPTIONS["indoor_preference"]
        assumptions.append("indoor_preference=no_preference")

    return resolved, assumptions


def build_constraints_summary(constraints: TaskConstraints) -> str:
    audience_label = constraints.audience.value if constraints.audience else "unknown"
    party_size_label = str(constraints.party_size) if constraints.party_size is not None else "unknown"
    duration_label = constraints.duration_preference.value if constraints.duration_preference else "unknown"
    start_time_label = constraints.start_time_preference.value if constraints.start_time_preference else "unknown"
    focus_label = constraints.plan_focus.value if constraints.plan_focus else "unknown"
    budget_label = constraints.budget_band.value if constraints.budget_band else "unknown"
    indoor_label = constraints.indoor_preference.value if constraints.indoor_preference else "unknown"
    origin_label = constraints.origin_hint or "unknown"
    return (
        f"audience={audience_label}, party_size={party_size_label}, "
        f"duration_preference={duration_label}, start_time_preference={start_time_label}, "
        f"plan_focus={focus_label}, "
        f"budget_band={budget_label}, indoor_preference={indoor_label}, "
        f"origin_hint={origin_label}"
    )


def _parse_audience(lowered: str, raw_text: str) -> Audience | None:
    if lowered in {Audience.FAMILY.value, Audience.FRIENDS.value, Audience.COUPLE.value}:
        return Audience(lowered)

    if any(token in raw_text for token in ("家人", "亲子", "孩子", "长辈")):
        return Audience.FAMILY
    if any(token in raw_text for token in ("朋友", "同事", "聚会")):
        return Audience.FRIENDS
    if any(token in raw_text for token in ("情侣", "约会", "纪念日", "男朋友", "女朋友")):
        return Audience.COUPLE
    return None


def _parse_budget_band(lowered: str, raw_text: str) -> BudgetBand | None:
    if lowered in {BudgetBand.LOW.value, BudgetBand.MID.value, BudgetBand.MID_HIGH.value}:
        return BudgetBand(lowered)

    if any(token in raw_text for token in ("便宜", "省点", "预算低")):
        return BudgetBand.LOW
    if any(token in raw_text for token in ("预算中等", "别太贵", "预算适中")):
        return BudgetBand.MID
    if any(token in raw_text for token in ("预算高", "品质一点", "放宽预算")):
        return BudgetBand.MID_HIGH

    number_match = re.search(r"(\d+)", raw_text)
    if not number_match:
        return None

    amount = int(number_match.group(1))
    if amount <= 200:
        return BudgetBand.LOW
    if amount <= 400:
        return BudgetBand.MID
    return BudgetBand.MID_HIGH


def _parse_indoor_preference(lowered: str, raw_text: str) -> IndoorPreference | None:
    if lowered in {
        IndoorPreference.INDOOR.value,
        IndoorPreference.OUTDOOR.value,
        IndoorPreference.NO_PREFERENCE.value,
    }:
        return IndoorPreference(lowered)

    if _matches_any_pattern(
        raw_text,
        (
            r"\bindoor\b",
            r"室内",
            r"尽量室内",
            r"不想.*(?:晒|吹|淋雨)",
            r"下雨也行",
        ),
    ):
        return IndoorPreference.INDOOR
    if _matches_any_pattern(
        raw_text,
        (
            r"\boutdoor\b",
            r"\bcitywalk\b",
            r"室外",
            r"户外",
            r"散步",
            r"公园",
            r"想走走",
            r"偏室外",
        ),
    ):
        return IndoorPreference.OUTDOOR
    if _matches_any_pattern(
        raw_text,
        (
            r"\bno[_\s-]?preference\b",
            r"都可以",
            r"都行",
            r"不限",
            r"无所谓",
            r"没所谓",
            r"随便",
        ),
    ):
        return IndoorPreference.NO_PREFERENCE
    return None


def _parse_origin_hint(raw_text: str) -> str | None:
    stripped = raw_text.strip()
    if not stripped or stripped.lower() == QUICK_PLAN_SKIP_VALUE:
        return None

    if any(token in stripped for token in ("出发", "从", "附近", "地铁", "商圈", "学校", "公司", "家", "都在")):
        patterns = (
            r"(?:我们|大家|都)\s*(?:从|在)\s*([^，。,；;]+)",
            r"(?:我)\s*(?:从|在)\s*([^，。,；;]+)",
            r"从\s*([^，。,；;]+?)(?:出发|过去|集合|$)",
            r"([^，。,；;]+?)(?:附近|商圈|地铁站|地铁沿线)",
        )
        for pattern in patterns:
            match = re.search(pattern, stripped)
            if match:
                hint = match.group(1).strip()
                if hint:
                    return hint[:40]
        return stripped[:40]

    return None


def _parse_party_size(raw_text: str) -> int | None:
    stripped = raw_text.strip()
    if _has_ambiguous_party_size(stripped):
        return None

    companion_match = re.search(r"我(?:和|跟|带)\s*(\d+)\s*个?(?:朋友|同学|同事|家人|小孩|孩子)", stripped)
    if companion_match:
        value = int(companion_match.group(1)) + 1
        if 1 <= value <= 20:
            return value

    exact_digit_match = re.search(r"(?<![-\d])(\d+)\s*(?:人|个人|位)(?!\s*(?:-|到|至))", stripped)
    if exact_digit_match:
        value = int(exact_digit_match.group(1))
        if 1 <= value <= 20:
            return value

    chinese_exact_map = {
        "一个人": 1,
        "一人": 1,
        "两个人": 2,
        "两人": 2,
        "二人": 2,
        "三个人": 3,
        "三人": 3,
        "四个人": 4,
        "四人": 4,
        "五个人": 5,
        "五人": 5,
        "六个人": 6,
        "六人": 6,
        "七个人": 7,
        "七人": 7,
        "八个人": 8,
        "八人": 8,
        "九个人": 9,
        "九人": 9,
        "十个人": 10,
        "十人": 10,
    }
    for token, value in chinese_exact_map.items():
        if token in stripped:
            return value

    if stripped.isdigit():
        value = int(stripped)
        if 1 <= value <= 20:
            return value

    digit_match = re.search(r"(\d+)\s*(?:人|位)", raw_text)
    if digit_match:
        return int(digit_match.group(1))

    compact_digit_match = re.search(r"(\d+)", raw_text)
    if compact_digit_match and any(token in raw_text for token in ("人", "位", "同行", "一起")):
        return int(compact_digit_match.group(1))

    chinese_map = {
        "一": 1,
        "两": 2,
        "俩": 2,
        "二": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
        "十": 10,
    }
    for token, value in chinese_map.items():
        if f"{token}个人" in raw_text or f"{token}位" in raw_text:
            return value
    return None


def _has_ambiguous_party_size(raw_text: str) -> bool:
    stripped = raw_text.strip()
    normalized = stripped.replace("～", "-").replace("—", "-").replace("~", "-")
    if re.search(r"\d+\s*(?:-|到|至)\s*\d+\s*(?:人|个人|个|位)?", normalized):
        return True
    if any(token in stripped for token in ("几个人", "几位", "多人", "四五", "三四", "五六")):
        return True
    return bool(
        re.search(
            r"(?:左右|大概|大约|约|差不多|可能|预计).*\d+|\d+.*(?:左右|大概|大约|约|差不多|可能|预计)",
            stripped,
        )
    )


def _parse_duration_preference(lowered: str, raw_text: str) -> DurationPreference | None:
    if lowered in {member.value for member in DurationPreference}:
        return DurationPreference(lowered)

    if any(token in raw_text for token in ("晚上", "夜里", "下班后", "夜宵", "深夜")):
        return DurationPreference.NIGHT
    if any(token in raw_text for token in ("一整天", "全天", "一天", "从早到晚")):
        return DurationPreference.FULL_DAY
    if any(token in raw_text for token in ("半天", "大半天")):
        return DurationPreference.HALF_DAY
    if any(token in raw_text for token in ("两三个小时", "2-3小时", "短一点", "一会儿")):
        return DurationPreference.SHORT

    hour_match = re.search(r"(\d+)\s*(?:个)?小时", raw_text)
    if hour_match:
        hours = int(hour_match.group(1))
        if hours <= 3:
            return DurationPreference.SHORT
        if hours <= 6:
            return DurationPreference.HALF_DAY
        return DurationPreference.FULL_DAY
    return None


def _parse_start_time_preference(lowered: str, raw_text: str) -> StartTimePreference | None:
    if lowered in {member.value for member in StartTimePreference}:
        return StartTimePreference(lowered)

    period_hint = _detect_start_time_period(raw_text)
    parsed_clock = _parse_time_expression(raw_text)
    if parsed_clock is not None:
        hour, minute = parsed_clock
        if period_hint == StartTimePreference.LATE_NIGHT and hour < 6:
            return StartTimePreference.LATE_NIGHT
        hour = _adjust_hour_for_period_hint(hour, period_hint)
        return _start_time_from_clock(hour, minute)

    return period_hint


def _parse_plan_focus(lowered: str, raw_text: str) -> PlanFocus | None:
    if lowered in {member.value for member in PlanFocus}:
        return PlanFocus(lowered)

    if any(token in raw_text for token in ("密室", "ktv", "KTV", "桌游", "剧本杀", "电玩", "DIY", "diy", "室内玩")):
        return PlanFocus.INDOOR_PLAY
    if any(token in raw_text for token in ("看展", "展览", "博物馆", "逛馆", "艺术", "文艺")):
        return PlanFocus.ART_CULTURE
    if any(token in raw_text for token in ("散步", "逛街", "citywalk", "商场", "买东西", "伴手礼")):
        return PlanFocus.WALK_AND_SHOP
    if any(token in raw_text for token in ("吃饭", "聊天", "聚餐", "咖啡", "甜品", "轻松逛逛")):
        return PlanFocus.EAT_CHAT
    return None


def _next_required_question(
    constraints: TaskConstraints,
    *,
    origin_clarification_skipped: bool = False,
) -> str | None:
    if constraints.audience is None:
        return AUDIENCE_QUESTION_ID
    if constraints.party_size is None:
        return PARTY_SIZE_QUESTION_ID
    if constraints.duration_preference is None:
        return DURATION_QUESTION_ID
    if constraints.start_time_preference is None:
        return START_TIME_QUESTION_ID
    if constraints.plan_focus is None:
        return PLAN_FOCUS_QUESTION_ID
    if constraints.budget_band is None:
        return BUDGET_QUESTION_ID
    if constraints.indoor_preference is None:
        return INDOOR_QUESTION_ID
    if constraints.origin_hint is None and not origin_clarification_skipped:
        return ORIGIN_QUESTION_ID
    return None


def _start_time_from_clock(hour: int, minute: int) -> StartTimePreference | None:
    if hour > 23 or minute > 59:
        return None
    slot = hour * 60 + minute
    if slot <= 13 * 60 + 30:
        return StartTimePreference.MIDDAY
    if slot <= 17 * 60 + 30:
        return StartTimePreference.AFTERNOON
    if slot <= 20 * 60 + 30:
        return StartTimePreference.EVENING
    return StartTimePreference.LATE_NIGHT


def _matches_any_pattern(raw_text: str, patterns: tuple[str, ...]) -> bool:
    lowered = raw_text.lower()
    return any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in patterns)


def _detect_start_time_period(raw_text: str) -> StartTimePreference | None:
    if _matches_any_pattern(
        raw_text,
        (
            r"中午",
            r"午饭",
            r"午餐",
            r"午间",
        ),
    ):
        return StartTimePreference.MIDDAY
    if _matches_any_pattern(
        raw_text,
        (
            r"下午",
            r"午后",
        ),
    ):
        return StartTimePreference.AFTERNOON
    if _matches_any_pattern(
        raw_text,
        (
            r"傍晚",
            r"晚上",
            r"晚饭",
            r"晚餐",
            r"下班后",
        ),
    ):
        return StartTimePreference.EVENING
    if _matches_any_pattern(
        raw_text,
        (
            r"凌晨",
            r"深夜",
            r"夜里",
            r"夜场",
        ),
    ):
        return StartTimePreference.LATE_NIGHT
    return None


def _parse_time_expression(raw_text: str) -> tuple[int, int] | None:
    normalized = raw_text.lower().strip()

    colon_match = re.search(r"(?<!\d)(\d{1,2})\s*:\s*(\d{1,2})(?!\d)", normalized)
    if colon_match:
        return int(colon_match.group(1)), int(colon_match.group(2))

    digit_match = re.search(
        r"(?<!\d)(\d{1,2})\s*(?:点|點|:)\s*(半|一刻|三刻|(\d{1,2})分?)?",
        normalized,
    )
    if digit_match:
        return int(digit_match.group(1)), _minute_from_modifier(digit_match.group(2), digit_match.group(3))

    chinese_match = re.search(
        r"([零一二两三四五六七八九十]+)\s*(?:点|點)\s*(半|一刻|三刻|([零一二两三四五六七八九十]{1,3})分?)?",
        normalized,
    )
    if chinese_match:
        hour = _parse_chinese_number(chinese_match.group(1))
        minute = _minute_from_modifier(
            chinese_match.group(2),
            None if chinese_match.group(3) is None else str(_parse_chinese_number(chinese_match.group(3))),
        )
        if hour is not None:
            return hour, minute
    return None


def _minute_from_modifier(keyword: str | None, explicit_minutes: str | None) -> int:
    if keyword == "半":
        return 30
    if keyword == "一刻":
        return 15
    if keyword == "三刻":
        return 45
    if explicit_minutes and explicit_minutes.isdigit():
        return int(explicit_minutes)
    return 0


def _adjust_hour_for_period_hint(
    hour: int,
    period_hint: StartTimePreference | None,
) -> int:
    if period_hint is None:
        return hour

    if period_hint == StartTimePreference.MIDDAY:
        if 1 <= hour <= 10:
            return hour + 12
        return hour

    if period_hint in {
        StartTimePreference.AFTERNOON,
        StartTimePreference.EVENING,
        StartTimePreference.LATE_NIGHT,
    } and 1 <= hour < 12:
        return hour + 12
    return hour


def _parse_chinese_number(token: str) -> int | None:
    mapping = {
        "零": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    if token.isdigit():
        return int(token)
    if token == "十":
        return 10
    if len(token) == 2 and token[0] == "十" and token[1] in mapping:
        return 10 + mapping[token[1]]
    if len(token) == 2 and token[1] == "十" and token[0] in mapping:
        return mapping[token[0]] * 10
    if len(token) == 3 and token[1] == "十" and token[0] in mapping and token[2] in mapping:
        return mapping[token[0]] * 10 + mapping[token[2]]
    if len(token) == 1 and token in mapping:
        return mapping[token]
    return None


def _is_manual_execute_answer(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized in {"confirm_execution", "确认执行", "我要确认执行", "我就是要确认执行"}


def _is_manual_refine_answer(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized in {"keep_planning", "继续补充条件", "继续规划", "只改一部分", "partial_change"}


def _enum_value(value) -> str | None:
    if value is None:
        return None
    if hasattr(value, "value"):
        return value.value
    return str(value)
