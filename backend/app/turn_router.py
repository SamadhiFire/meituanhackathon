from __future__ import annotations

from app.llm_runtime import llm_runtime
from app.schemas import RouteDecision, RouteType, TaskState, TurnRequest, UIAction


EXPLAIN_KEYWORDS = ("为什么", "为何", "怎么选", "原因", "为啥", "解释一下")
PAUSE_KEYWORDS = ("先暂停", "稍后继续", "晚点再说", "先放一放", "先挂起", "pause", "later")
EXPLICIT_NEW_TASK_KEYWORDS = (
    "重新来一个",
    "再来一个",
    "再来一套",
    "给我做一套",
    "再给我做一套",
    "另外再给我做一套",
    "另外一套",
    "另一套",
    "新的需求",
    "新任务",
    "new task",
    "new request",
    "another one",
    "start over",
)
PATCH_KEYWORDS = (
    "预算",
    "室内",
    "室外",
    "家人",
    "朋友",
    "情侣",
    "亲子",
    "保留",
    "换一个",
    "改成",
    "继续刚才",
    "基于这个",
    "在这个基础上",
    "别太贵",
    "不要太远",
    "budget",
    "indoor",
    "outdoor",
)
FRESH_DEMAND_HINTS = (
    "今天",
    "明天",
    "周末",
    "下午",
    "晚上",
    "想",
    "安排",
    "出去玩",
    "约会",
    "带家人",
    "today",
    "tomorrow",
    "date",
    "plan",
)
NEW_VERSION_HINTS = (
    "版给我看看",
    "版本给我看看",
    "再做一套",
    "再来一套",
)
HIGH_RISK_HESITATION_TOKENS = ("先看看吧", "不确定", "还是再想想", "maybe", "?")


def route_turn(turn_request: TurnRequest, task_state: TaskState) -> RouteDecision:
    text = turn_request.text.strip()

    if turn_request.ui_action == UIAction.ANSWER_CLARIFICATION:
        return RouteDecision(
            route_type=RouteType.CLARIFICATION_ANSWER,
            confidence=0.98,
            reason="当前输入来自澄清问题的回答。",
        )

    if turn_request.ui_action == UIAction.CONFIRM_PLAN:
        return _high_risk_decision(
            route_type=RouteType.CONFIRM_EXECUTION,
            text=text,
            task_state=task_state,
        )

    if turn_request.ui_action == UIAction.PARTIAL_CONFIRM:
        return _high_risk_decision(
            route_type=RouteType.PARTIAL_CONFIRMATION,
            text=text,
            task_state=task_state,
        )

    if turn_request.ui_action == UIAction.RESUME_TASK:
        return RouteDecision(
            route_type=RouteType.RESUME_TASK,
            confidence=0.90,
            reason="用户显式要求继续当前旧任务。",
        )

    if any(keyword in text for keyword in PAUSE_KEYWORDS):
        return RouteDecision(
            route_type=RouteType.PAUSE_REQUEST,
            confidence=0.92,
            reason="文本里包含暂停意图。",
        )

    if any(keyword in text for keyword in EXPLAIN_KEYWORDS):
        return RouteDecision(
            route_type=RouteType.EXPLAIN_REQUEST,
            confidence=0.90,
            reason="文本里包含解释型追问。",
        )

    if _has_task_context(turn_request, task_state):
        if _looks_like_new_task(text):
            return RouteDecision(
                route_type=RouteType.NEW_TASK,
                confidence=0.90,
                reason="已有上下文，但这句话更像是在发起一条新的需求。",
            )

        if _looks_like_same_task_patch(text):
            return RouteDecision(
                route_type=RouteType.UPDATE_CONSTRAINTS,
                confidence=0.90,
                reason="已有上下文，而且文本更像是在补充或修改当前约束。",
            )

        llm_decision = llm_runtime.classify_route(
            text=text,
            has_task_context=True,
            has_main_plan=task_state.main_plan is not None,
            constraints_summary=task_state.constraints_summary,
            plan_summary=task_state.plan_summary,
        )
        if llm_decision is not None:
            return llm_decision

        return RouteDecision(
            route_type=RouteType.UPDATE_CONSTRAINTS,
            confidence=0.72,
            reason="已有任务上下文，但这句话不够明确，先按同任务补充处理。",
        )

    return RouteDecision(
        route_type=RouteType.NEW_TASK,
        confidence=0.84,
        reason="当前输入被视为一条新的任务起点。",
    )


def _high_risk_decision(
    route_type: RouteType,
    text: str,
    task_state: TaskState,
) -> RouteDecision:
    if task_state.main_plan is None:
        return RouteDecision(
            route_type=route_type,
            confidence=0.32,
            reason="当前没有可确认的方案上下文，不能直接放行高风险动作。",
        )

    if route_type == RouteType.PARTIAL_CONFIRMATION and len(text.strip()) < 2:
        return RouteDecision(
            route_type=route_type,
            confidence=0.48,
            reason="局部确认缺少足够的改动说明。",
        )

    if route_type == RouteType.CONFIRM_EXECUTION and any(
        token in text.lower() for token in HIGH_RISK_HESITATION_TOKENS
    ):
        return RouteDecision(
            route_type=route_type,
            confidence=0.43,
            reason="文本表达里仍有犹豫，先进入安全确认。",
        )

    return RouteDecision(
        route_type=route_type,
        confidence=0.95 if route_type == RouteType.CONFIRM_EXECUTION else 0.90,
        reason="用户动作与当前方案上下文一致。",
    )


def _has_task_context(turn_request: TurnRequest, task_state: TaskState) -> bool:
    return bool(
        turn_request.active_task_id
        or task_state.main_plan is not None
        or task_state.plan_summary
        or task_state.constraints_summary
        or task_state.clarification_count > 0
    )


def _looks_like_new_task(text: str) -> bool:
    lowered = text.lower()
    if any(keyword in text for keyword in EXPLICIT_NEW_TASK_KEYWORDS):
        return True
    if any(keyword in text for keyword in NEW_VERSION_HINTS):
        return True
    if any(word in text for word in ("情侣版", "约会版", "家庭版", "亲子版")) and any(
        marker in text for marker in ("另外", "再来", "一套", "版本", "给我看看")
    ):
        return True
    if "另外" in text and "一套" in text:
        return True
    return any(keyword in lowered for keyword in FRESH_DEMAND_HINTS) and not _looks_like_same_task_patch(text)


def _looks_like_same_task_patch(text: str) -> bool:
    lowered = text.lower()
    return any(keyword in text for keyword in PATCH_KEYWORDS) or any(
        keyword in lowered for keyword in PATCH_KEYWORDS
    )
