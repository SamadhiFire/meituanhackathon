from __future__ import annotations

import re
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app import executor, recovery
from app.config import (
    APP_NAME,
    APP_VERSION,
    FRONTEND_ORIGIN_REGEX,
    FRONTEND_ORIGINS,
    SESSION_COOKIE_MAX_AGE,
    SESSION_COOKIE_NAME,
)
from app.llm_runtime import llm_runtime
from app.logging_store import logging_store
from app.mock_tools import mock_tools
from app.planner import PartialPlanLocks, build_candidate_plans
from app.scorer import select_scored_plans
from app.scheduler import (
    AUDIENCE_QUESTION_ID,
    BUDGET_QUESTION_ID,
    DURATION_QUESTION_ID,
    INDOOR_QUESTION_ID,
    MANUAL_CONFIRM_QUESTION_ID,
    ORIGIN_QUESTION_ID,
    PARTY_SIZE_QUESTION_ID,
    PLAN_FOCUS_QUESTION_ID,
    QUICK_PLAN_SKIP_VALUE,
    START_TIME_QUESTION_ID,
    build_clarification_question,
    build_constraints_summary,
    decide_schedule,
    extract_constraints_patch,
    merge_constraints_v2,
)
from app.schemas import (
    ConversationState,
    ConfirmWithPaymentRequest,
    ConfirmWithPaymentResponse,
    CreateConversationRequest,
    CreatePaymentSplitRequest,
    ExecutionResult,
    ExecutionState,
    GroupTurnRequest,
    GroupTurnResponse,
    HealthResponse,
    InviteMemberRequest,
    LLMHealthResponse,
    NextUIAction,
    PaymentMode,
    PaymentSplitResponse,
    PlanExplanation,
    ReplayLogEntry,
    RecoveryAction,
    RecoveryDecisionPayload,
    RouteDecision,
    RouteType,
    ScheduleDecision,
    SchedulerStage,
    SessionState,
    TaskState,
    TurnEvent,
    TurnPayload,
    TurnRequest,
    TurnResponse,
    UIAction,
)
from app.state_store import state_store
from app.turn_router import route_turn


app = FastAPI(title=APP_NAME, version=APP_VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_origin_regex=FRONTEND_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

HIGH_RISK_CONFIDENCE_THRESHOLD = 0.85
MAX_REPLAN_COUNT = 3


class _ConversationTurnRequest:
    def __init__(self, session_id: str) -> None:
        self.cookies = {SESSION_COOKIE_NAME: session_id}


def _should_persist_group_message(payload: GroupTurnRequest) -> bool:
    normalized = payload.text.strip().lower()
    hidden_control_messages = {
        (UIAction.CONFIRM_PLAN, "confirm_execution"),
        (UIAction.RESUME_TASK, "resume_execution"),
        (UIAction.RESUME_TASK, "accept_fallback"),
    }
    return (payload.ui_action, normalized) not in hidden_control_messages


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    llm_snapshot = llm_runtime.config_snapshot()
    return HealthResponse(
        status="ok",
        app_name=APP_NAME,
        version=APP_VERSION,
        llm_enabled=llm_snapshot["enabled"],
        llm_provider=llm_snapshot["provider"],
        llm_model=llm_snapshot["model"],
    )


@app.get("/api/health/llm", response_model=LLMHealthResponse)
def llm_health() -> LLMHealthResponse:
    probe_result = llm_runtime.probe()
    return LLMHealthResponse(
        enabled=probe_result.enabled,
        provider=probe_result.provider,
        model=probe_result.model,
        endpoint=probe_result.endpoint,
        reachable=probe_result.reachable,
        latency_ms=probe_result.latency_ms,
        error=probe_result.error,
        sample=probe_result.sample,
    )


@app.get("/api/logs/{session_id}", response_model=list[ReplayLogEntry])
def get_logs(session_id: str) -> list[ReplayLogEntry]:
    return logging_store.get_session_logs(session_id)


@app.get("/api/conversations", response_model=list[ConversationState])
def list_conversations() -> list[ConversationState]:
    return state_store.list_conversations()


@app.post("/api/conversations", response_model=ConversationState)
def create_conversation(payload: CreateConversationRequest) -> ConversationState:
    return state_store.create_conversation(
        owner_user_id=payload.owner_user_id,
        owner_name=payload.owner_name,
        title=payload.title,
    )


@app.get("/api/conversations/{conversation_id}", response_model=ConversationState)
def get_conversation(conversation_id: str) -> ConversationState:
    return _get_conversation_or_404(conversation_id)


@app.post("/api/conversations/{conversation_id}/invite", response_model=ConversationState)
def invite_member(conversation_id: str, payload: InviteMemberRequest) -> ConversationState:
    conversation = state_store.invite_member(
        conversation_id=conversation_id,
        display_name=payload.display_name,
        user_id=payload.user_id,
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="conversation_not_found")
    return conversation


@app.post("/api/conversations/{conversation_id}/turn", response_model=GroupTurnResponse)
def group_turn(conversation_id: str, payload: GroupTurnRequest) -> GroupTurnResponse:
    conversation = _get_conversation_or_404(conversation_id)
    actor = state_store.find_conversation_member(conversation, payload.actor_user_id)
    if actor is None or actor.is_ai:
        raise HTTPException(status_code=400, detail="invalid_actor")

    triggered = payload.is_ai_mentioned or _mentions_ai(payload.text) or payload.ui_action != UIAction.SUBMIT_TEXT
    if _should_persist_group_message(payload):
        state_store.append_group_message(
            conversation=conversation,
            actor_user_id=payload.actor_user_id,
            content=payload.text,
            is_ai_mentioned=triggered,
        )

    conversation = _get_conversation_or_404(conversation_id)
    if not triggered:
        return GroupTurnResponse(conversation=conversation, ai_triggered=False)

    if payload.ui_action == UIAction.CONFIRM_PLAN and payload.actor_user_id != conversation.owner_user_id:
        assistant_message = "需要由发起人确认后才能执行或下单；其他成员可以继续 @小团 补充偏好。"
        state_store.append_group_message(
            conversation=conversation,
            actor_user_id="ai_assistant",
            content=assistant_message,
            is_ai_mentioned=False,
        )
        return GroupTurnResponse(
            conversation=_get_conversation_or_404(conversation_id),
            ai_triggered=True,
            error_message=assistant_message,
        )

    if payload.ui_action == UIAction.CONFIRM_PLAN:
        _validate_plan_version_or_409(conversation, payload.plan_version)

    clean_text = _strip_ai_mention(payload.text).strip() or payload.text
    latest_turn = conversation.latest_turn
    is_cold_conversation = conversation.active_task_id is None and latest_turn is None
    _apply_group_origin_hints(conversation, payload.actor_user_id, clean_text)

    turn_request = TurnRequest(
        text=clean_text,
        ui_action=payload.ui_action,
        active_task_id=None
        if is_cold_conversation
        else payload.active_task_id or conversation.active_task_id,
        plan_version=None
        if is_cold_conversation
        else payload.plan_version
        or (latest_turn.state_summary.plan_version if latest_turn else None),
        pending_question_id=None if is_cold_conversation else payload.pending_question_id,
        selected_plan_id=payload.selected_plan_id,
        partial_confirm=payload.partial_confirm,
    )
    turn_response = turn(
        turn_request=turn_request,
        request=_ConversationTurnRequest(
            f"group_access_{conversation_id}_{payload.actor_user_id}"
        ),  # type: ignore[arg-type]
        response=Response(),
    )

    conversation = _get_conversation_or_404(conversation_id)
    conversation.active_task_id = turn_response.state_summary.active_task_id
    conversation.latest_turn = turn_response
    _apply_group_origin_hints(conversation, payload.actor_user_id, clean_text)
    state_store.save_conversation(conversation)
    state_store.append_group_message(
        conversation=conversation,
        actor_user_id="ai_assistant",
        content=turn_response.assistant_message,
        is_ai_mentioned=False,
    )
    return GroupTurnResponse(
        conversation=_get_conversation_or_404(conversation_id),
        turn_response=turn_response,
        ai_triggered=True,
    )


@app.post("/api/conversations/{conversation_id}/payment", response_model=PaymentSplitResponse)
def create_payment_split(
    conversation_id: str,
    payload: CreatePaymentSplitRequest,
) -> PaymentSplitResponse:
    conversation = _get_conversation_or_404(conversation_id)
    if payload.actor_user_id != conversation.owner_user_id:
        raise HTTPException(status_code=403, detail="only_owner_can_create_payment")

    try:
        payment = state_store.create_payment_split(
            conversation=conversation,
            mode=payload.mode,
            total_amount=payload.total_amount,
            selected_user_ids=payload.selected_user_ids,
            plan_id=payload.plan_id,
            plan_version=payload.plan_version,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PaymentSplitResponse(
        conversation=_get_conversation_or_404(conversation_id),
        payment=payment,
    )


@app.post("/api/conversations/{conversation_id}/confirm-with-payment", response_model=ConfirmWithPaymentResponse)
def confirm_with_payment(
    conversation_id: str,
    payload: ConfirmWithPaymentRequest,
) -> ConfirmWithPaymentResponse:
    conversation = _get_conversation_or_404(conversation_id)
    if payload.actor_user_id != conversation.owner_user_id:
        raise HTTPException(status_code=403, detail="only_owner_can_confirm_with_payment")

    _validate_plan_version_or_409(conversation, payload.plan_version)
    _validate_plan_id_or_409(conversation, payload.plan_id)

    existing_payment = conversation.payment
    if (
        payload.idempotency_key
        and existing_payment is not None
        and existing_payment.idempotency_key == payload.idempotency_key
    ):
        if _conversation_execution_already_started(conversation):
            return ConfirmWithPaymentResponse(
                conversation=conversation,
                payment=existing_payment,
                turn_response=conversation.latest_turn,
                ai_triggered=True,
            )

    try:
        payment = state_store.create_payment_split(
            conversation=conversation,
            mode=payload.mode,
            total_amount=payload.total_amount,
            selected_user_ids=payload.selected_user_ids,
            plan_id=payload.plan_id,
            plan_version=payload.plan_version,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    confirm_response = group_turn(
        conversation_id,
        GroupTurnRequest(
            text="confirm_execution",
            actor_user_id=payload.actor_user_id,
            ui_action=UIAction.CONFIRM_PLAN,
            is_ai_mentioned=True,
            active_task_id=conversation.active_task_id,
            plan_version=payload.plan_version,
            pending_question_id=None,
            selected_plan_id=payload.plan_id,
        ),
    )
    return ConfirmWithPaymentResponse(
        conversation=confirm_response.conversation,
        payment=payment,
        turn_response=confirm_response.turn_response,
        ai_triggered=confirm_response.ai_triggered,
        error_message=confirm_response.error_message,
    )


@app.post("/api/turn", response_model=TurnResponse)
def turn(turn_request: TurnRequest, request: Request, response: Response) -> TurnResponse:
    session_cookie = request.cookies.get(SESSION_COOKIE_NAME)
    session_state = state_store.get_or_create_session(session_cookie)

    current_task_id = turn_request.active_task_id or session_state.active_task_id
    current_task_state = state_store.get_or_create_task(current_task_id)
    route_decision = route_turn(turn_request, current_task_state)

    task_state = _resolve_target_task(
        session_state=session_state,
        current_task_state=current_task_state,
        route_decision=route_decision,
    )
    execution_state = state_store.get_or_create_execution(task_state.task_id)

    if turn_request.selected_plan_id:
        _apply_selected_plan(task_state, turn_request.selected_plan_id)

    active_question_id = turn_request.pending_question_id or session_state.pending_question_id
    extraction = extract_constraints_patch(
        turn_request.text,
        active_question_id,
        current_constraints=task_state.constraints,
        enable_llm=route_decision.route_type
        in {
            RouteType.NEW_TASK,
            RouteType.UPDATE_CONSTRAINTS,
            RouteType.CLARIFICATION_ANSWER,
        },
    )
    merge_result = merge_constraints_v2(task_state, extraction.patch)
    task_state.constraints = merge_result.merged
    if active_question_id == ORIGIN_QUESTION_ID and _is_skip_requested(turn_request):
        task_state.origin_clarification_skipped = True
    if task_state.constraints.origin_hint:
        task_state.origin_clarification_skipped = False
    task_state.conflict_flags = merge_result.conflict_flags
    task_state.change_history.extend(merge_result.change_history)
    task_state.constraints_summary = build_constraints_summary(task_state.constraints)

    scenario_id = _resolve_task_scenario(
        turn_text=turn_request.text,
        route_decision=route_decision,
        task_state=task_state,
    )
    _update_task_runtime_flags(turn_request.text, task_state, route_decision)

    _update_session_state(session_state, turn_request, task_state, route_decision)

    if route_decision.route_type == RouteType.PAUSE_REQUEST:
        execution_state.execution_status = "task_paused"
        execution_state.pause_reason = "用户主动暂停当前任务。"
        session_state.awaiting_user_action = NextUIAction.RESUME_TASK
        return _finalize_response(
            assistant_message="任务已经先挂起。你稍后可以继续这条任务，不会丢当前方案版本。",
            next_ui_action=NextUIAction.TASK_PAUSED,
            payload=_base_payload(
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scenario_id=scenario_id,
                requested_change_scope=turn_request.partial_confirm.requested_change_scope
                if turn_request.partial_confirm
                else None,
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            scheduler_decision=ScheduleDecision(
                stage=SchedulerStage.EXECUTE_GATE,
                reason="用户主动触发暂停。",
            ),
            response=response,
        )

    if _should_trigger_manual_confirm(route_decision):
        question = build_clarification_question(MANUAL_CONFIRM_QUESTION_ID)
        session_state.awaiting_user_action = NextUIAction.MANUAL_CONFIRM
        return _finalize_response(
            assistant_message="这句话有执行风险，我先确认一下你的真实意图，避免误执行。",
            next_ui_action=NextUIAction.MANUAL_CONFIRM,
            payload=TurnPayload(
                route_type=route_decision.route_type.value,
                clarification=question,
                scenario_id=scenario_id,
                conflict_flags=task_state.conflict_flags,
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=_set_execution_status(
                execution_state,
                status="awaiting_manual_confirmation",
                pause_reason=None,
            ),
            route_decision=route_decision,
            scheduler_decision=ScheduleDecision(
                stage=SchedulerStage.CLARIFY,
                reason="高风险动作置信度不足，退回安全确认。",
                blocking_question_id=MANUAL_CONFIRM_QUESTION_ID,
            ),
            response=response,
        )

    schedule_decision = decide_schedule(
        route_decision=route_decision,
        task_state=task_state,
        pending_question_id=active_question_id,
        extracted_constraints=extraction,
        skip_requested=_is_skip_requested(turn_request),
        clarification_answer_text=turn_request.text,
    )

    if _should_stop_for_replan_limit(task_state, route_decision, schedule_decision):
        decision = recovery.handle_execution_failure(
            task_state,
            execution_state,
            "REPLAN_LIMIT_REACHED",
        )
        return _build_recovery_response(
            assistant_message=decision.message,
            next_ui_action=decision.next_ui_action,
            recovery_payload=decision,
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            scenario_id=scenario_id,
            response=response,
        )

    if schedule_decision.stage == SchedulerStage.CLARIFY:
        question = build_clarification_question(
            schedule_decision.blocking_question_id or AUDIENCE_QUESTION_ID
        )
        task_state.clarification_count += 1
        session_state.pending_question_id = question.question_id
        session_state.awaiting_user_action = (
            NextUIAction.MANUAL_CONFIRM
            if question.question_id == MANUAL_CONFIRM_QUESTION_ID
            else NextUIAction.ANSWER_CLARIFICATION
        )
        return _finalize_response(
            assistant_message=_clarification_message(question.question_id, bool(task_state.conflict_flags)),
            next_ui_action=session_state.awaiting_user_action,
            payload=TurnPayload(
                route_type=route_decision.route_type.value,
                clarification=question,
                scenario_id=scenario_id,
                conflict_flags=task_state.conflict_flags,
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=_set_execution_status(
                execution_state,
                status=(
                    "awaiting_manual_confirmation"
                    if question.question_id == MANUAL_CONFIRM_QUESTION_ID
                    else "awaiting_clarification"
                ),
                pause_reason=None,
            ),
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            response=response,
        )

    if schedule_decision.stage == SchedulerStage.EXPLAIN:
        explanation = _build_explanation(task_state)
        session_state.pending_question_id = None
        session_state.awaiting_user_action = (
            NextUIAction.CONFIRM_PLAN if task_state.main_plan else NextUIAction.ANSWER_CLARIFICATION
        )
        return _finalize_response(
            assistant_message=_explanation_message(explanation),
            next_ui_action=session_state.awaiting_user_action,
            payload=_base_payload(
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scenario_id=scenario_id,
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=_set_execution_status(
                execution_state,
                status="planned" if task_state.main_plan else "awaiting_clarification",
                pause_reason=None,
            ),
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            response=response,
        )

    if schedule_decision.stage == SchedulerStage.EXECUTE_GATE:
        return _handle_execute_gate(
            turn_request=turn_request,
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            schedule_decision=schedule_decision,
            scenario_id=scenario_id,
            response=response,
        )

    partial_plan_locks = _build_partial_plan_locks(task_state, turn_request)

    planning_artifact = build_candidate_plans(
        scenario_id=scenario_id,
        constraints=task_state.constraints,
        partial_plan_locks=partial_plan_locks,
    )
    main_plan, fallback_plan, explanation = select_scored_plans(
        candidates=planning_artifact.candidates,
        constraints=planning_artifact.applied_constraints,
    )

    if main_plan is not None:
        _bump_plan_version_if_needed(task_state, route_decision.route_type)
        task_state.main_plan = main_plan
        task_state.fallback_plan = fallback_plan
        task_state.plan_summary = main_plan.summary
        task_state.last_explanation = explanation.main_reasons
        task_state.defaults_applied = planning_artifact.assumptions
        task_state.constraints = planning_artifact.applied_constraints
        task_state.confirmed_constraints = planning_artifact.applied_constraints.model_copy(deep=True)
        task_state.constraints_summary = build_constraints_summary(task_state.constraints)
        session_state.pending_question_id = None
        session_state.awaiting_user_action = (
            NextUIAction.PARTIAL_CONFIRM
            if route_decision.route_type == RouteType.PARTIAL_CONFIRMATION
            else NextUIAction.CONFIRM_PLAN
        )

        return _finalize_response(
            assistant_message=_plan_message(
                route_type=route_decision.route_type,
                needs_quick_plan=schedule_decision.needs_quick_plan,
                plan_version=task_state.plan_version,
            ),
            next_ui_action=session_state.awaiting_user_action,
            payload=_base_payload(
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scenario_id=scenario_id,
                requested_change_scope=(
                    turn_request.partial_confirm.requested_change_scope
                    if turn_request.partial_confirm
                    else None
                ),
                accepted_nodes=(
                    turn_request.partial_confirm.accepted_nodes
                    if turn_request.partial_confirm
                    else []
                ),
                rejected_nodes=(
                    turn_request.partial_confirm.rejected_nodes
                    if turn_request.partial_confirm
                    else []
                ),
                locked_subchains=(
                    turn_request.partial_confirm.locked_subchains
                    if turn_request.partial_confirm
                    else []
                ),
                assumptions=planning_artifact.assumptions,
                explanation=explanation,
                mock_results={
                    tool_name: tool_result.model_dump()
                    for tool_name, tool_result in planning_artifact.mock_results.items()
                },
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=_set_execution_status(
                execution_state,
                status="planned",
                pause_reason=None,
            ),
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            response=response,
            include_plan_generated=True,
        )

    fallback_question = build_clarification_question(BUDGET_QUESTION_ID)
    task_state.clarification_count += 1
    session_state.pending_question_id = fallback_question.question_id
    session_state.awaiting_user_action = NextUIAction.ANSWER_CLARIFICATION
    return _finalize_response(
        assistant_message="这一轮 mock 候选太少了，我先补问一个预算问题，再给你更稳的一版方案。",
        next_ui_action=NextUIAction.ANSWER_CLARIFICATION,
        payload=TurnPayload(
            route_type=route_decision.route_type.value,
            clarification=fallback_question,
            scenario_id=scenario_id,
            conflict_flags=task_state.conflict_flags,
        ),
        session_state=session_state,
        task_state=task_state,
        execution_state=_set_execution_status(
            execution_state,
            status="awaiting_clarification",
            pause_reason=None,
        ),
        route_decision=route_decision,
        scheduler_decision=schedule_decision,
        response=response,
    )


def _get_conversation_or_404(conversation_id: str) -> ConversationState:
    conversation = state_store.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="conversation_not_found")
    return conversation


def _validate_plan_version_or_409(conversation: ConversationState, plan_version: str | None) -> None:
    latest_version = conversation.latest_turn.state_summary.plan_version if conversation.latest_turn else None
    if latest_version and plan_version and plan_version != latest_version:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "stale_plan_version",
                "expected_plan_version": latest_version,
                "received_plan_version": plan_version,
            },
        )


def _validate_plan_id_or_409(conversation: ConversationState, plan_id: str | None) -> None:
    if plan_id is None or conversation.latest_turn is None:
        return
    main_plan = conversation.latest_turn.payload.main_plan
    fallback_plan = conversation.latest_turn.payload.fallback_plan
    valid_plan_ids = {
        plan.plan_id
        for plan in (main_plan, fallback_plan)
        if plan is not None
    }
    if valid_plan_ids and plan_id not in valid_plan_ids:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "stale_plan_id",
                "valid_plan_ids": sorted(valid_plan_ids),
                "received_plan_id": plan_id,
            },
        )


def _conversation_execution_already_started(conversation: ConversationState) -> bool:
    if conversation.active_task_id is None:
        return False
    execution = state_store.get_or_create_execution(conversation.active_task_id)
    return execution.execution_status not in {
        "draft",
        "planned",
        "ready_to_execute",
        "awaiting_clarification",
        "awaiting_manual_confirmation",
    }


def _apply_group_origin_hints(
    conversation: ConversationState,
    actor_user_id: str,
    text: str,
) -> None:
    hints = _extract_group_origin_hints(conversation, actor_user_id, text)
    if not hints and not _looks_like_group_origin(text):
        return

    task_state = (
        state_store.get_or_create_task(conversation.active_task_id)
        if conversation.active_task_id
        else None
    )
    default_origin = _extract_default_origin_hint(text)
    updated = False

    if default_origin:
        conversation.origin_hint = default_origin
        if task_state is not None:
            task_state.constraints.origin_hint = default_origin
        updated = True

    for user_id, origin_hint in hints.items():
        for member in conversation.members:
            if member.user_id == user_id:
                member.origin_hint = origin_hint
                if task_state is not None:
                    task_state.member_origin_hints[user_id] = origin_hint
                if (
                    task_state is not None
                    and user_id == actor_user_id
                    and not task_state.constraints.origin_hint
                ):
                    task_state.constraints.origin_hint = origin_hint
                updated = True
                break

    if updated:
        if task_state is not None:
            state_store.save_task(task_state)
        state_store.save_conversation(conversation)


def _extract_group_origin_hints(
    conversation: ConversationState,
    actor_user_id: str,
    text: str,
) -> dict[str, str]:
    hints: dict[str, str] = {}
    actor_origin = _match_origin_after_subject(text, ("我", "本人"))
    if actor_origin:
        hints[actor_user_id] = actor_origin

    for member in conversation.members:
        if member.is_ai:
            continue
        origin = _match_origin_after_subject(text, (member.display_name, member.user_id))
        if origin:
            hints[member.user_id] = origin
    return hints


def _match_origin_after_subject(text: str, subjects: tuple[str, ...]) -> str | None:
    for subject in subjects:
        if not subject:
            continue
        match = re.search(
            rf"{re.escape(subject)}\s*(?:从|在)\s*([^，。,；;\n]+?)(?:出发|过去|集合|$|，|。|,|;)",
            text,
        )
        if match:
            return match.group(1).strip()[:40]
    return None


def _extract_default_origin_hint(text: str) -> str | None:
    match = re.search(r"(?:我们|大家|都)\s*(?:从|在)\s*([^，。,；;\n]+)", text)
    if match:
        return match.group(1).strip()[:40]
    match = re.search(r"从\s*([^，。,；;\n]+?)(?:出发|过去|集合|$)", text)
    if match:
        return match.group(1).strip()[:40]
    return None


def _looks_like_group_origin(text: str) -> bool:
    return any(token in text for token in ("出发", "从", "附近", "地铁", "学校", "公司", "家"))


def _mentions_ai(text: str) -> bool:
    lowered = text.lower()
    return any(token in lowered for token in ("@小团", "@ai", "@ai助手", "@助手"))


def _strip_ai_mention(text: str) -> str:
    cleaned = text
    for token in ("@小团", "@AI助手", "@ai助手", "@AI", "@ai", "@助手"):
        cleaned = cleaned.replace(token, "")
    return cleaned


def _handle_execute_gate(
    turn_request: TurnRequest,
    session_state: SessionState,
    task_state: TaskState,
    execution_state: ExecutionState,
    route_decision: RouteDecision,
    schedule_decision: ScheduleDecision,
    scenario_id: str,
    response: Response,
) -> TurnResponse:
    if execution_state.execution_status == "awaiting_fallback_choice":
        if turn_request.selected_plan_id and task_state.main_plan is not None:
            execution_state.execution_status = "planned"
            execution_state.result = ExecutionResult()
            session_state.awaiting_user_action = NextUIAction.CONFIRM_PLAN
        elif task_state.fallback_plan is not None:
            return _build_recovery_response(
                assistant_message="主方案失败后当前可切换备选，你可以接受备选方案继续执行。",
                next_ui_action=NextUIAction.CHOOSE_FALLBACK,
                recovery_payload=recovery.switch_fallback(
                    task_state,
                    execution_state.result.failure_code if execution_state.result else "FALLBACK_REQUIRED",
                ),
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                scenario_id=scenario_id,
                response=response,
            )

    if execution_state.execution_status == "task_paused":
        if turn_request.selected_plan_id and task_state.fallback_plan is not None:
            _apply_selected_plan(task_state, turn_request.selected_plan_id)
            execution_state.execution_status = "planned"
            execution_state.pause_reason = None
            execution_state.result = ExecutionResult()
        elif turn_request.ui_action == UIAction.RESUME_TASK:
            execution_state.pause_reason = None
            if execution_state.result and execution_state.result.failure_code:
                session_state.awaiting_user_action = NextUIAction.MANUAL_CONFIRM
                session_state.pending_question_id = MANUAL_CONFIRM_QUESTION_ID
                execution_state.execution_status = "manual_review"
                payload = _base_payload(
                    task_state=task_state,
                    execution_state=execution_state,
                    route_decision=route_decision,
                    scenario_id=scenario_id,
                )
                payload.clarification = build_clarification_question(MANUAL_CONFIRM_QUESTION_ID)
                return _finalize_response(
                    assistant_message="我已经恢复这条旧任务和当前版本。上一轮停在异常状态，你现在可以决定继续执行、改走备选，或回到局部重规划。",
                    next_ui_action=NextUIAction.MANUAL_CONFIRM,
                    payload=payload,
                    session_state=session_state,
                    task_state=task_state,
                    execution_state=execution_state,
                    route_decision=route_decision,
                    scheduler_decision=schedule_decision,
                    response=response,
                )

            session_state.pending_question_id = None
            session_state.awaiting_user_action = (
                NextUIAction.CONFIRM_PLAN if task_state.main_plan else NextUIAction.ANSWER_CLARIFICATION
            )
            execution_state.execution_status = "planned" if task_state.main_plan else "awaiting_clarification"
            return _finalize_response(
                assistant_message="我已经恢复这条旧任务和当前版本，你可以继续确认执行，或者再补充一点条件。",
                next_ui_action=session_state.awaiting_user_action,
                payload=_base_payload(
                    task_state=task_state,
                    execution_state=execution_state,
                    route_decision=route_decision,
                    scenario_id=scenario_id,
                ),
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                response=response,
            )
        else:
            session_state.awaiting_user_action = NextUIAction.RESUME_TASK
            return _finalize_response(
                assistant_message=execution_state.pause_reason or "任务仍处于挂起状态，你可以稍后继续它。",
                next_ui_action=NextUIAction.TASK_PAUSED,
                payload=_base_payload(
                    task_state=task_state,
                    execution_state=execution_state,
                    route_decision=route_decision,
                    scenario_id=scenario_id,
                ),
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                response=response,
            )

    if execution_state.execution_status in {"held", "hold_expiring", "renewed"} and executor.is_hold_expired(
        execution_state
    ):
        executor.mark_plan_expired_not_committed(execution_state)
        task_state.scenario_step = 0
        decision = recovery.handle_execution_failure(
            task_state,
            execution_state,
            execution_state.result.failure_code if execution_state.result else "PLAN_EXPIRED_NOT_COMMITTED",
        )
        return _build_recovery_response(
            assistant_message=decision.message,
            next_ui_action=decision.next_ui_action,
            recovery_payload=decision,
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            scenario_id=scenario_id,
            response=response,
        )

    if execution_state.execution_status == "hold_expiring":
        renew_item = executor.renew(task_state, execution_state)
        if renew_item.status != "ok":
            decision = recovery.handle_execution_failure(
                task_state,
                execution_state,
                execution_state.result.failure_code if execution_state.result else None,
            )
            return _build_recovery_response(
                assistant_message=decision.message,
                next_ui_action=decision.next_ui_action,
                recovery_payload=decision,
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                scenario_id=scenario_id,
                response=response,
            )

    if execution_state.execution_status in {
        "draft",
        "planned",
        "ready_to_execute",
        "awaiting_manual_confirmation",
        "manual_review",
        "plan_expired_not_committed",
    }:
        executor.start_attempt(execution_state)
        pre_check_item = executor.pre_check(task_state, execution_state)
        if pre_check_item.status != "ok":
            decision = recovery.handle_execution_failure(
                task_state,
                execution_state,
                execution_state.result.failure_code if execution_state.result else None,
            )
            return _build_recovery_response(
                assistant_message=decision.message,
                next_ui_action=decision.next_ui_action,
                recovery_payload=decision,
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                scenario_id=scenario_id,
                response=response,
            )

        hold_item = executor.hold(task_state, execution_state)
        if hold_item.status != "ok":
            decision = recovery.handle_execution_failure(
                task_state,
                execution_state,
                execution_state.result.failure_code if execution_state.result else None,
            )
            return _build_recovery_response(
                assistant_message=decision.message,
                next_ui_action=decision.next_ui_action,
                recovery_payload=decision,
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                scenario_id=scenario_id,
                response=response,
            )

        if executor.should_warn_expiring(execution_state):
            execution_state.execution_status = "hold_expiring"
            session_state.awaiting_user_action = NextUIAction.HOLD_EXPIRING
            return _finalize_response(
                assistant_message="资源已经锁定成功，但快过期了。我先提醒你，并准备走一次短续期。",
                next_ui_action=NextUIAction.HOLD_EXPIRING,
                payload=_base_payload(
                    task_state=task_state,
                    execution_state=execution_state,
                    route_decision=route_decision,
                    scenario_id=scenario_id,
                ),
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                response=response,
            )

    commit_item = executor.commit(task_state, execution_state)
    if commit_item.status == "ok":
        session_state.awaiting_user_action = NextUIAction.SHOW_RESULT
        return _finalize_response(
            assistant_message="执行链已完成：预检查、资源锁定、提交全部成功。",
            next_ui_action=NextUIAction.SHOW_RESULT,
            payload=_base_payload(
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scenario_id=scenario_id,
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            response=response,
        )

    if commit_item.status == "uncertain":
        decision = _probe_until_stop_or_success(
            task_state=task_state,
            execution_state=execution_state,
        )
        if decision is not None:
            return _build_recovery_response(
                assistant_message=decision.message,
                next_ui_action=decision.next_ui_action,
                recovery_payload=decision,
                session_state=session_state,
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scheduler_decision=schedule_decision,
                scenario_id=scenario_id,
                response=response,
            )

        session_state.awaiting_user_action = NextUIAction.SHOW_RESULT
        return _finalize_response(
            assistant_message="虽然提交曾超时，但后续状态探测确认已经成功。",
            next_ui_action=NextUIAction.SHOW_RESULT,
            payload=_base_payload(
                task_state=task_state,
                execution_state=execution_state,
                route_decision=route_decision,
                scenario_id=scenario_id,
            ),
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            scheduler_decision=schedule_decision,
            response=response,
            )

    decision = recovery.compensate(task_state, execution_state)
    return _build_recovery_response(
        assistant_message=decision.message,
        next_ui_action=decision.next_ui_action,
        recovery_payload=decision,
        session_state=session_state,
        task_state=task_state,
        execution_state=execution_state,
        route_decision=route_decision,
        scheduler_decision=schedule_decision,
        scenario_id=scenario_id,
        response=response,
    )


def _probe_until_stop_or_success(
    task_state: TaskState,
    execution_state: ExecutionState,
) -> RecoveryDecisionPayload | None:
    while execution_state.uncertain_count < 2:
        probe_item = executor.probe_status(task_state, execution_state)
        if probe_item.status == "ok":
            return None

        decision = recovery.handle_execution_failure(
            task_state,
            execution_state,
            execution_state.result.failure_code if execution_state.result else None,
        )
        if decision.next_ui_action == NextUIAction.RESUME_TASK:
            continue
        return decision

    return recovery.task_pause(
        execution_state,
        reason="连续两次 status probe 仍不确定，系统先停下来等待你决定。",
        failure_code=execution_state.result.failure_code if execution_state.result else "STATUS_UNCERTAIN",
    )


def _build_recovery_response(
    assistant_message: str,
    next_ui_action: NextUIAction,
    recovery_payload: RecoveryDecisionPayload,
    session_state: SessionState,
    task_state: TaskState,
    execution_state: ExecutionState,
    route_decision: RouteDecision,
    scheduler_decision: ScheduleDecision,
    scenario_id: str,
    response: Response,
) -> TurnResponse:
    session_state.awaiting_user_action = next_ui_action
    if recovery_payload.pause_reason:
        execution_state.pause_reason = recovery_payload.pause_reason

    clarification = None
    if recovery_payload.next_ui_action == NextUIAction.CHOOSE_FALLBACK:
        execution_state.execution_status = "awaiting_fallback_choice"
        session_state.pending_question_id = None
    elif recovery_payload.next_ui_action == NextUIAction.TASK_PAUSED:
        execution_state.execution_status = "task_paused"
        session_state.pending_question_id = None
    elif recovery_payload.next_ui_action == NextUIAction.MANUAL_CONFIRM:
        if recovery_payload.action != RecoveryAction.COMPENSATE:
            execution_state.execution_status = "manual_review"
        session_state.pending_question_id = MANUAL_CONFIRM_QUESTION_ID
        clarification = build_clarification_question(MANUAL_CONFIRM_QUESTION_ID)
    else:
        session_state.pending_question_id = None

    payload = _base_payload(
        task_state=task_state,
        execution_state=execution_state,
        route_decision=route_decision,
        scenario_id=scenario_id,
    )
    payload.clarification = clarification
    payload.recovery = recovery_payload
    return _finalize_response(
        assistant_message=assistant_message,
        next_ui_action=next_ui_action,
        payload=payload,
        session_state=session_state,
        task_state=task_state,
        execution_state=execution_state,
        route_decision=route_decision,
        scheduler_decision=scheduler_decision,
        response=response,
    )


def _resolve_target_task(
    session_state: SessionState,
    current_task_state: TaskState,
    route_decision: RouteDecision,
) -> TaskState:
    if route_decision.route_type != RouteType.NEW_TASK:
        return current_task_state

    if not _task_has_context(current_task_state):
        session_state.pending_question_id = None
        return current_task_state

    session_state.pending_question_id = None
    session_state.awaiting_user_action = NextUIAction.ANSWER_CLARIFICATION
    return state_store.create_task()


def _resolve_task_scenario(
    turn_text: str,
    route_decision: RouteDecision,
    task_state: TaskState,
) -> str:
    explicit_scenario_id = mock_tools.extract_scenario_id(turn_text)

    if explicit_scenario_id is not None:
        task_state.scenario_id = explicit_scenario_id
        task_state.scenario_step = 0
        return task_state.scenario_id

    if route_decision.route_type == RouteType.NEW_TASK and not _task_has_context(task_state):
        task_state.scenario_id = "normal"
        task_state.scenario_step = 0

    if not task_state.scenario_id:
        task_state.scenario_id = "normal"
        task_state.scenario_step = 0

    return task_state.scenario_id


def _update_task_runtime_flags(
    turn_text: str,
    task_state: TaskState,
    route_decision: RouteDecision,
) -> None:
    explicit_chaos_mode = mock_tools.extract_chaos_mode(turn_text)
    explicit_chaos_profile = mock_tools.extract_chaos_profile(turn_text)
    if explicit_chaos_mode is not None:
        task_state.chaos_mode = explicit_chaos_mode
        task_state.chaos_profile = explicit_chaos_profile if explicit_chaos_mode else None
        return

    if route_decision.route_type == RouteType.NEW_TASK and not _task_has_context(task_state):
        task_state.chaos_mode = False
        task_state.chaos_profile = None


def _update_session_state(
    session_state: SessionState,
    turn_request: TurnRequest,
    task_state: TaskState,
    route_decision: RouteDecision,
) -> None:
    session_state.active_task_id = task_state.task_id
    session_state.last_ui_action = turn_request.ui_action
    session_state.router_confidence = route_decision.confidence
    task_state.last_route_type = route_decision.route_type


def _should_trigger_manual_confirm(route_decision: RouteDecision) -> bool:
    return (
        route_decision.route_type in {RouteType.CONFIRM_EXECUTION, RouteType.PARTIAL_CONFIRMATION}
        and route_decision.confidence < HIGH_RISK_CONFIDENCE_THRESHOLD
    )


def _is_skip_requested(turn_request: TurnRequest) -> bool:
    return (
        turn_request.ui_action == UIAction.ANSWER_CLARIFICATION
        and turn_request.text.strip().lower() == QUICK_PLAN_SKIP_VALUE
    )


def _should_stop_for_replan_limit(
    task_state: TaskState,
    route_decision: RouteDecision,
    schedule_decision: ScheduleDecision,
) -> bool:
    if schedule_decision.stage != SchedulerStage.PLAN:
        return False

    if task_state.main_plan is None:
        return False

    if route_decision.route_type not in {
        RouteType.UPDATE_CONSTRAINTS,
        RouteType.PARTIAL_CONFIRMATION,
        RouteType.CLARIFICATION_ANSWER,
        RouteType.RESUME_TASK,
    }:
        return False

    return task_state.replan_count >= MAX_REPLAN_COUNT


def _clarification_message(question_id: str, has_conflict: bool) -> str:
    if has_conflict:
        return "我发现你这一轮和之前已确认的偏好有冲突，先帮你澄清一下关键选择。"
    if question_id == AUDIENCE_QUESTION_ID:
        return "为了先给你拼出更像样的方案，我先确认一下这次主要和谁一起去。"
    if question_id == PARTY_SIZE_QUESTION_ID:
        return "我再确认一下大概几个人同行，人数会直接影响适合的场子、包间和路线节奏。"
    if question_id == DURATION_QUESTION_ID:
        return "我还差一个时长信息，这会决定是做短局、半天局，还是夜场路线。"
    if question_id == START_TIME_QUESTION_ID:
        return "我再确认一下大概几点开始，这会影响能订到的场次和前后路线怎么接。"
    if question_id == PLAN_FOCUS_QUESTION_ID:
        return "再告诉我这次更偏哪种体验，我就能从大批候选里筛出更像样的路线。"
    if question_id == BUDGET_QUESTION_ID:
        return "再补一个预算档位，我就能把主方案和备选方案一起排出来。"
    if question_id == INDOOR_QUESTION_ID:
        return "最后再定一下更偏室内还是户外，我会顺手把不稳妥的候选筛掉。"
    if question_id == MANUAL_CONFIRM_QUESTION_ID:
        return "这句话存在高风险歧义，我先确认一下你的真实意图。"
    return "我还差一个关键条件，补上之后就继续给你往下排方案。"


def _plan_message(route_type: RouteType, needs_quick_plan: bool, plan_version: str) -> str:
    if needs_quick_plan:
        return f"信息还不够完整，我先按默认假设给你一版快速方案。当前版本是 {plan_version}。"
    if route_type == RouteType.CLARIFICATION_ANSWER:
        return f"收到你的补充，我已经给出主方案和备选方案。当前版本是 {plan_version}。"
    if route_type == RouteType.UPDATE_CONSTRAINTS:
        return f"我根据你刚补充的偏好，重新给你排了一版 {plan_version} 方案。"
    if route_type == RouteType.PARTIAL_CONFIRMATION:
        return f"我按结构化 partial_confirm 保留了已接受节点，并生成了 {plan_version} 方案。"
    if route_type == RouteType.RESUME_TASK:
        return f"我已经恢复这条任务，并重新整理出当前的 {plan_version} 方案。"
    return f"我先给你拼了一版主方案和备选方案。当前版本是 {plan_version}。"


def _build_explanation(task_state: TaskState) -> PlanExplanation:
    if task_state.main_plan is None:
        return PlanExplanation(
            main_reasons=["当前还没有主方案，先补完澄清或生成一版方案。"],
            fallback_tradeoffs=["暂时没有可解释的备选方案。"],
        )

    llm_explanation = llm_runtime.build_explanation(task_state)
    if llm_explanation is not None:
        return llm_explanation

    return PlanExplanation(
        main_reasons=task_state.last_explanation or task_state.main_plan.reasons,
        fallback_tradeoffs=(
            task_state.fallback_plan.reasons
            if task_state.fallback_plan
            else ["当前暂时没有可比较的备选方案。"]
        ),
    )


def _explanation_message(explanation: PlanExplanation) -> str:
    return "主方案排第一，主要因为：" + "；".join(explanation.main_reasons[:3])


def _bump_plan_version_if_needed(task_state: TaskState, route_type: RouteType) -> None:
    has_existing_plan = task_state.main_plan is not None
    if not has_existing_plan:
        task_state.plan_version = "v1"
        return

    if route_type in {
        RouteType.UPDATE_CONSTRAINTS,
        RouteType.PARTIAL_CONFIRMATION,
        RouteType.CLARIFICATION_ANSWER,
        RouteType.RESUME_TASK,
    }:
        task_state.replan_count += 1
        task_state.plan_version = f"v{task_state.replan_count + 1}"


def _set_execution_status(
    execution_state: ExecutionState,
    status: str,
    pause_reason: str | None,
) -> ExecutionState:
    execution_state.execution_status = status
    if pause_reason is not None:
        execution_state.pause_reason = pause_reason
    return execution_state


def _base_payload(
    task_state: TaskState,
    execution_state: ExecutionState,
    route_decision: RouteDecision,
    scenario_id: str,
    requested_change_scope: str | None = None,
    accepted_nodes: list[str] | None = None,
    rejected_nodes: list[str] | None = None,
    locked_subchains: list[str] | None = None,
    assumptions: list[str] | None = None,
    explanation: PlanExplanation | None = None,
    mock_results: dict | None = None,
) -> TurnPayload:
    return TurnPayload(
        route_type=route_decision.route_type.value,
        main_plan=task_state.main_plan,
        fallback_plan=task_state.fallback_plan,
        explanation=explanation or _build_explanation(task_state),
        assumptions=assumptions or task_state.defaults_applied,
        accepted_nodes=accepted_nodes or [],
        rejected_nodes=rejected_nodes or [],
        locked_subchains=locked_subchains or [],
        requested_change_scope=requested_change_scope,
        scenario_id=scenario_id,
        chaos_mode=task_state.chaos_mode,
        chaos_profile=task_state.chaos_profile,
        conflict_flags=task_state.conflict_flags,
        change_history=task_state.change_history[-8:],
        execution_timeline=execution_state.timeline,
        execution_result=execution_state.result,
        mock_results=mock_results or {},
    )


def _build_partial_plan_locks(task_state: TaskState, turn_request: TurnRequest) -> PartialPlanLocks | None:
    partial_confirm = turn_request.partial_confirm
    if partial_confirm is None or task_state.main_plan is None:
        return None

    current_activity = _find_stop_name(task_state, "activity")
    current_restaurant = _find_stop_name(task_state, "restaurant")
    requested_scope = partial_confirm.requested_change_scope
    accepted_nodes = set(partial_confirm.accepted_nodes)
    rejected_nodes = set(partial_confirm.rejected_nodes)
    locked_nodes = set(partial_confirm.locked_subchains)

    locked_activity_name = None
    locked_restaurant_name = None
    avoid_activity_names: set[str] = set()
    avoid_restaurant_names: set[str] = set()

    if current_activity and (
        requested_scope == "restaurant_only"
        or "activity" in accepted_nodes
        or "activity" in locked_nodes
    ):
        locked_activity_name = current_activity

    if current_restaurant and (
        requested_scope == "activity_only"
        or "restaurant" in accepted_nodes
        or "restaurant" in locked_nodes
    ):
        locked_restaurant_name = current_restaurant

    if current_activity and "activity" in rejected_nodes:
        avoid_activity_names.add(current_activity)

    if current_restaurant and "restaurant" in rejected_nodes:
        avoid_restaurant_names.add(current_restaurant)

    return PartialPlanLocks(
        locked_activity_name=locked_activity_name,
        locked_restaurant_name=locked_restaurant_name,
        avoid_activity_names=avoid_activity_names or None,
        avoid_restaurant_names=avoid_restaurant_names or None,
    )


def _find_stop_name(task_state: TaskState, stop_kind: str) -> str | None:
    if task_state.main_plan is None:
        return None

    for stop in task_state.main_plan.stops:
        if stop.kind == stop_kind:
            return stop.name
    return None


def _apply_selected_plan(task_state: TaskState, selected_plan_id: str) -> None:
    if task_state.fallback_plan is None or task_state.fallback_plan.plan_id != selected_plan_id:
        return

    task_state.main_plan = task_state.fallback_plan
    task_state.fallback_plan = None
    task_state.plan_summary = task_state.main_plan.summary
    task_state.replan_count += 1
    task_state.plan_version = f"v{task_state.replan_count + 1}"
    task_state.scenario_id = "normal"
    task_state.scenario_step = 0
    task_state.chaos_mode = False
    task_state.chaos_profile = None


def _finalize_response(
    assistant_message: str,
    next_ui_action: NextUIAction,
    payload: TurnPayload,
    session_state: SessionState,
    task_state: TaskState,
    execution_state: ExecutionState,
    route_decision: RouteDecision,
    scheduler_decision: ScheduleDecision,
    response: Response,
    include_plan_generated: bool = False,
) -> TurnResponse:
    events = _build_events(
        route_decision=route_decision,
        scheduler_decision=scheduler_decision,
        include_plan_generated=include_plan_generated,
        plan_version=task_state.plan_version,
    )
    execution_state.latest_events = events

    state_store.save_session(session_state)
    state_store.save_task(task_state)
    state_store.save_execution(execution_state)

    state_summary = state_store.build_state_summary(
        session=session_state,
        task=task_state,
        execution=execution_state,
    )

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_state.session_id,
        max_age=SESSION_COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
    )

    turn_response = TurnResponse(
        assistant_message=assistant_message,
        state_summary=state_summary,
        next_ui_action=next_ui_action,
        payload=payload,
        events=events,
    )
    logging_store.append(
        _build_replay_log_entry(
            session_state=session_state,
            task_state=task_state,
            execution_state=execution_state,
            route_decision=route_decision,
            scheduler_decision=scheduler_decision,
            turn_response=turn_response,
        )
    )
    return turn_response


def _build_replay_log_entry(
    session_state: SessionState,
    task_state: TaskState,
    execution_state: ExecutionState,
    route_decision: RouteDecision,
    scheduler_decision: ScheduleDecision,
    turn_response: TurnResponse,
) -> ReplayLogEntry:
    return ReplayLogEntry(
        timestamp=datetime.now(UTC).isoformat(),
        session_id=session_state.session_id,
        task_id=task_state.task_id,
        plan_version=task_state.plan_version,
        scenario_id=task_state.scenario_id,
        scenario_step=task_state.scenario_step,
        execution_attempt=execution_state.attempt_count,
        full_state_snapshot={
            "session": session_state.model_dump(mode="json"),
            "task": task_state.model_dump(mode="json"),
            "execution": execution_state.model_dump(mode="json"),
        },
        state_patch={
            "last_ui_action": session_state.last_ui_action.value,
            "active_task_id": session_state.active_task_id,
            "plan_version": task_state.plan_version,
            "constraint_changes": [item.model_dump(mode="json") for item in task_state.change_history[-8:]],
            "conflict_flags": [item.model_dump(mode="json") for item in task_state.conflict_flags],
            "execution_status": execution_state.execution_status,
        },
        router_decision={
            **route_decision.model_dump(mode="json"),
            "scheduler_stage": scheduler_decision.stage.value,
            "scheduler_reason": scheduler_decision.reason,
        },
        tool_input_output=_build_tool_input_output_records(
            turn_response=turn_response,
            execution_state=execution_state,
        ),
        recovery_branch=(
            turn_response.payload.recovery.model_dump(mode="json")
            if turn_response.payload.recovery
            else None
        ),
        final_outcome={
            "assistant_message": turn_response.assistant_message,
            "next_ui_action": turn_response.next_ui_action.value,
            "state_summary": turn_response.state_summary.model_dump(mode="json"),
            "execution_result": (
                turn_response.payload.execution_result.model_dump(mode="json")
                if turn_response.payload.execution_result
                else None
            ),
            "events": [event.model_dump(mode="json") for event in turn_response.events],
        },
    )


def _build_tool_input_output_records(
    turn_response: TurnResponse,
    execution_state: ExecutionState,
):
    records = []

    for tool_name, tool_output in turn_response.payload.mock_results.items():
        records.append(
            {
                "tool_name": tool_name,
                "tool_input": {"scenario_id": turn_response.payload.scenario_id},
                "tool_output": tool_output,
            }
        )

    if turn_response.payload.execution_timeline:
        current_attempt = max(execution_state.attempt_count, 1)
        attempt_items = [
            item.model_dump(mode="json")
            for item in turn_response.payload.execution_timeline
            if item.attempt == current_attempt
        ]
        records.append(
            {
                "tool_name": "execution_runtime",
                "tool_input": {"attempt": current_attempt},
                "tool_output": {"timeline": attempt_items},
            }
        )

    return records


def _build_events(
    route_decision: RouteDecision,
    scheduler_decision: ScheduleDecision,
    include_plan_generated: bool,
    plan_version: str,
) -> list[TurnEvent]:
    timestamp = datetime.now(UTC).isoformat()
    events = [
        TurnEvent(
            type="router_decided",
            message=(
                f"Router 将这一轮分流为 {route_decision.route_type.value}，"
                f"置信度 {route_decision.confidence:.2f}。"
            ),
            timestamp=timestamp,
        ),
        TurnEvent(
            type="scheduler_decided",
            message=f"Scheduler 选择 {scheduler_decision.stage.value} 路径：{scheduler_decision.reason}",
            timestamp=timestamp,
        ),
    ]

    if include_plan_generated:
        events.append(
            TurnEvent(
                type="plan_generated",
                message=f"已生成方案版本 {plan_version}，前端可以展示主方案与备选方案。",
                timestamp=timestamp,
            )
        )

    events.append(
        TurnEvent(
            type="final",
            message="TurnResponse 已生成，前端可以按 next_ui_action 切换对应界面。",
            timestamp=timestamp,
        )
    )
    return events


def _task_has_context(task_state: TaskState) -> bool:
    return bool(
        task_state.main_plan is not None
        or task_state.plan_summary
        or task_state.constraints_summary
        or task_state.clarification_count > 0
    )
