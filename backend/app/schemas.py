from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class UIAction(StrEnum):
    SUBMIT_TEXT = "submit_text"
    ANSWER_CLARIFICATION = "answer_clarification"
    CONFIRM_PLAN = "confirm_plan"
    PARTIAL_CONFIRM = "partial_confirm"
    RESUME_TASK = "resume_task"


class NextUIAction(StrEnum):
    ANSWER_CLARIFICATION = "answer_clarification"
    CONFIRM_PLAN = "confirm_plan"
    PARTIAL_CONFIRM = "partial_confirm"
    MANUAL_CONFIRM = "manual_confirm"
    HOLD_EXPIRING = "hold_expiring"
    CHOOSE_FALLBACK = "choose_fallback"
    TASK_PAUSED = "task_paused"
    RESUME_TASK = "resume_task"
    SHOW_RESULT = "show_result"


class RouteType(StrEnum):
    NEW_TASK = "new_task"
    CLARIFICATION_ANSWER = "clarification_answer"
    UPDATE_CONSTRAINTS = "update_constraints"
    CONFIRM_EXECUTION = "confirm_execution"
    PARTIAL_CONFIRMATION = "partial_confirmation"
    RESUME_TASK = "resume_task"
    EXPLAIN_REQUEST = "explain_request"
    PAUSE_REQUEST = "pause_request"


class SchedulerStage(StrEnum):
    CLARIFY = "clarify"
    PLAN = "plan"
    EXPLAIN = "explain"
    EXECUTE_GATE = "execute_gate"


class Audience(StrEnum):
    FAMILY = "family"
    FRIENDS = "friends"
    COUPLE = "couple"


class BudgetBand(StrEnum):
    LOW = "low"
    MID = "mid"
    MID_HIGH = "mid_high"


class IndoorPreference(StrEnum):
    INDOOR = "indoor"
    OUTDOOR = "outdoor"
    NO_PREFERENCE = "no_preference"


class DurationPreference(StrEnum):
    SHORT = "short"
    HALF_DAY = "half_day"
    FULL_DAY = "full_day"
    NIGHT = "night"


class PlanFocus(StrEnum):
    EAT_CHAT = "eat_chat"
    ART_CULTURE = "art_culture"
    INDOOR_PLAY = "indoor_play"
    WALK_AND_SHOP = "walk_and_shop"


class StartTimePreference(StrEnum):
    MIDDAY = "midday"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    LATE_NIGHT = "late_night"


class RecoveryAction(StrEnum):
    RETRY = "retry"
    SWITCH_FALLBACK = "switch_fallback"
    DOWNGRADE = "downgrade"
    PARTIAL_REPLAN = "partial_replan"
    ASK_CONFIRM = "ask_confirm"
    COMPENSATE = "compensate"
    TASK_PAUSE = "task_pause"


class TurnEvent(BaseModel):
    type: str
    message: str
    timestamp: str


class StateSummary(BaseModel):
    session_id: str
    active_task_id: str
    plan_version: str
    router_confidence: float
    replan_count: int
    execution_status: str
    expires_at: str | None = None
    renew_count: int = 0
    uncertain_count: int = 0
    pause_reason: str | None = None
    chaos_mode: bool = False


class PartialConfirmRequest(BaseModel):
    accepted_nodes: list[str] = Field(default_factory=list)
    rejected_nodes: list[str] = Field(default_factory=list)
    locked_subchains: list[str] = Field(default_factory=list)
    requested_change_scope: str = "full_plan"


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    ui_action: UIAction = UIAction.SUBMIT_TEXT
    active_task_id: str | None = None
    plan_version: str | None = None
    pending_question_id: str | None = None
    selected_plan_id: str | None = None
    partial_confirm: PartialConfirmRequest | None = None


class ClarificationOption(BaseModel):
    id: str
    label: str
    value: str


class ClarificationQuestion(BaseModel):
    question_id: str
    title: str
    prompt: str
    options: list[ClarificationOption]
    allow_skip: bool = False


class PlanStop(BaseModel):
    kind: str
    name: str
    area: str
    duration_minutes: int
    price_band: str
    is_indoor: bool
    entity_id: str | None = None
    source_domain: str | None = None
    subtype: str | None = None


class PlanCard(BaseModel):
    plan_id: str
    title: str
    display_title: str | None = None
    summary: str
    target_group: str
    budget_band: str
    estimated_total_cost: int
    total_distance_km: float
    distance_scope: str = "route_inner"
    route_fit_label: str
    origin_fit_score: float | None = None
    origin_notes: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    stops: list[PlanStop] = Field(default_factory=list)
    source_bundle_id: str | None = None
    source_profile_id: str | None = None
    weather_id: str | None = None
    combo_type: str | None = None
    active_exception_rule_ids: list[str] = Field(default_factory=list)


class PlanExplanation(BaseModel):
    main_reasons: list[str] = Field(default_factory=list)
    fallback_tradeoffs: list[str] = Field(default_factory=list)


class ConstraintChange(BaseModel):
    field: str
    old_value: str | None = None
    new_value: str | None = None
    source: str = "user_patch"
    timestamp: str


class ConflictFlag(BaseModel):
    field: str
    old_value: str | None = None
    new_value: str | None = None
    reason: str
    requires_clarification: bool = False


class ExecutionTimelineItem(BaseModel):
    step: str
    status: str
    message: str
    timestamp: str
    code: str | None = None
    attempt: int = 1


class ExecutionResult(BaseModel):
    reservation_token: str | None = None
    expires_at: str | None = None
    order_id: str | None = None
    booking_id: str | None = None
    queue_id: str | None = None
    failure_code: str | None = None
    pause_reason: str | None = None
    recovery_action: str | None = None


class RecoveryDecisionPayload(BaseModel):
    action: RecoveryAction
    message: str
    next_ui_action: NextUIAction
    pause_reason: str | None = None
    failure_code: str | None = None


class TurnPayload(BaseModel):
    route_type: str | None = None
    clarification: ClarificationQuestion | None = None
    main_plan: PlanCard | None = None
    fallback_plan: PlanCard | None = None
    explanation: PlanExplanation | None = None
    assumptions: list[str] = Field(default_factory=list)
    accepted_nodes: list[str] = Field(default_factory=list)
    rejected_nodes: list[str] = Field(default_factory=list)
    locked_subchains: list[str] = Field(default_factory=list)
    requested_change_scope: str | None = None
    scenario_id: str | None = None
    chaos_mode: bool = False
    chaos_profile: str | None = None
    conflict_flags: list[ConflictFlag] = Field(default_factory=list)
    change_history: list[ConstraintChange] = Field(default_factory=list)
    execution_timeline: list[ExecutionTimelineItem] = Field(default_factory=list)
    execution_result: ExecutionResult | None = None
    recovery: RecoveryDecisionPayload | None = None
    mock_results: dict[str, Any] = Field(default_factory=dict)


class ToolInputOutputRecord(BaseModel):
    tool_name: str
    tool_input: dict[str, Any] = Field(default_factory=dict)
    tool_output: dict[str, Any] = Field(default_factory=dict)


class ReplayLogEntry(BaseModel):
    timestamp: str
    session_id: str
    task_id: str
    plan_version: str
    scenario_id: str
    scenario_step: int
    execution_attempt: int
    full_state_snapshot: dict[str, Any]
    state_patch: dict[str, Any]
    router_decision: dict[str, Any]
    tool_input_output: list[ToolInputOutputRecord] = Field(default_factory=list)
    recovery_branch: dict[str, Any] | None = None
    final_outcome: dict[str, Any]


class TurnResponse(BaseModel):
    assistant_message: str
    state_summary: StateSummary
    next_ui_action: NextUIAction
    payload: TurnPayload
    events: list[TurnEvent]


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    llm_enabled: bool = False
    llm_provider: str | None = None
    llm_model: str | None = None


class LLMHealthResponse(BaseModel):
    enabled: bool
    provider: str
    model: str | None = None
    endpoint: str | None = None
    reachable: bool | None = None
    latency_ms: int | None = None
    error: str | None = None
    sample: str | None = None


class ParticipantRole(StrEnum):
    OWNER = "owner"
    MEMBER = "member"
    AI = "ai"


class PaymentMode(StrEnum):
    OWNER_PAYS = "owner_pays"
    SPLIT_BILL = "split_bill"


class PaymentStatus(StrEnum):
    NOT_STARTED = "not_started"
    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class SplitParticipantStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    EXCLUDED = "excluded"


class ConversationMember(BaseModel):
    user_id: str
    display_name: str
    role: ParticipantRole = ParticipantRole.MEMBER
    is_ai: bool = False
    joined_at: str
    origin_hint: str | None = None


class GroupMessage(BaseModel):
    message_id: str
    conversation_id: str
    actor_user_id: str
    actor_name: str
    content: str
    is_ai_mentioned: bool = False
    created_at: str


class PaymentSplitParticipant(BaseModel):
    user_id: str
    display_name: str
    amount: float
    status: SplitParticipantStatus = SplitParticipantStatus.PENDING


class PaymentSplitState(BaseModel):
    payment_id: str
    conversation_id: str
    mode: PaymentMode
    total_amount: float
    plan_id: str | None = None
    plan_version: str | None = None
    idempotency_key: str | None = None
    selected_user_ids: list[str] = Field(default_factory=list)
    participants: list[PaymentSplitParticipant] = Field(default_factory=list)
    status: PaymentStatus = PaymentStatus.NOT_STARTED
    created_at: str
    payment_expires_at: str


class ConversationState(BaseModel):
    conversation_id: str
    title: str
    owner_user_id: str
    origin_hint: str | None = None
    active_task_id: str | None = None
    members: list[ConversationMember] = Field(default_factory=list)
    messages: list[GroupMessage] = Field(default_factory=list)
    latest_turn: TurnResponse | None = None
    payment: PaymentSplitState | None = None
    created_at: str
    updated_at: str


class CreateConversationRequest(BaseModel):
    owner_user_id: str = "user_owner"
    owner_name: str = "我"
    title: str | None = None


class InviteMemberRequest(BaseModel):
    user_id: str | None = None
    display_name: str


class GroupTurnRequest(BaseModel):
    text: str = Field(min_length=1)
    actor_user_id: str = "user_owner"
    ui_action: UIAction = UIAction.SUBMIT_TEXT
    is_ai_mentioned: bool = True
    active_task_id: str | None = None
    plan_version: str | None = None
    pending_question_id: str | None = None
    selected_plan_id: str | None = None
    partial_confirm: PartialConfirmRequest | None = None


class GroupTurnResponse(BaseModel):
    conversation: ConversationState
    turn_response: TurnResponse | None = None
    ai_triggered: bool = False
    error_message: str | None = None


class CreatePaymentSplitRequest(BaseModel):
    actor_user_id: str = "user_owner"
    mode: PaymentMode
    total_amount: float = Field(gt=0)
    selected_user_ids: list[str] = Field(default_factory=list)
    plan_id: str | None = None
    plan_version: str | None = None
    idempotency_key: str | None = None


class ConfirmWithPaymentRequest(CreatePaymentSplitRequest):
    pass


class PaymentSplitResponse(BaseModel):
    conversation: ConversationState
    payment: PaymentSplitState


class ConfirmWithPaymentResponse(BaseModel):
    conversation: ConversationState
    payment: PaymentSplitState
    turn_response: TurnResponse | None = None
    ai_triggered: bool = False
    error_message: str | None = None


class MockToolResult(BaseModel):
    items: list[dict[str, Any]]
    status: str
    error_code: str | None = None
    scenario_id: str
    latency_ms: int


class ScriptStepResult(BaseModel):
    op: str
    status: str
    message: str
    code: str | None = None
    reservation_token: str | None = None
    expires_in_seconds: int | None = None
    order_id: str | None = None
    booking_id: str | None = None
    queue_id: str | None = None
    recovery_hint: str | None = None


class TaskConstraints(BaseModel):
    audience: Audience | None = None
    party_size: int | None = None
    duration_preference: DurationPreference | None = None
    start_time_preference: StartTimePreference | None = None
    plan_focus: PlanFocus | None = None
    budget_band: BudgetBand | None = None
    indoor_preference: IndoorPreference | None = None
    origin_hint: str | None = None


class ConstraintExtractionResult(BaseModel):
    patch: TaskConstraints = Field(default_factory=TaskConstraints)
    recognized_fields: list[str] = Field(default_factory=list)


class MergePolicyResult(BaseModel):
    merged: TaskConstraints
    conflict_flags: list[ConflictFlag] = Field(default_factory=list)
    change_history: list[ConstraintChange] = Field(default_factory=list)
    needs_clarification: bool = False


class SessionState(BaseModel):
    session_id: str
    active_task_id: str
    pending_question_id: str | None = None
    last_ui_action: UIAction = UIAction.SUBMIT_TEXT
    router_confidence: float = 0.0
    awaiting_user_action: NextUIAction = NextUIAction.CONFIRM_PLAN


class TaskState(BaseModel):
    task_id: str
    constraints_summary: str = ""
    plan_version: str = "v1"
    replan_count: int = 0
    plan_summary: str = ""
    scenario_id: str = "normal"
    scenario_step: int = 0
    chaos_mode: bool = False
    chaos_profile: str | None = None
    constraints: TaskConstraints = Field(default_factory=TaskConstraints)
    confirmed_constraints: TaskConstraints = Field(default_factory=TaskConstraints)
    defaults_applied: list[str] = Field(default_factory=list)
    clarification_count: int = 0
    last_route_type: RouteType | None = None
    last_explanation: list[str] = Field(default_factory=list)
    conflict_flags: list[ConflictFlag] = Field(default_factory=list)
    change_history: list[ConstraintChange] = Field(default_factory=list)
    main_plan: PlanCard | None = None
    fallback_plan: PlanCard | None = None
    member_origin_hints: dict[str, str] = Field(default_factory=dict)
    origin_clarification_skipped: bool = False


class ExecutionState(BaseModel):
    task_id: str
    execution_status: str = "draft"
    attempt_count: int = 0
    reservation_token: str | None = None
    expires_at: str | None = None
    renew_count: int = 0
    uncertain_count: int = 0
    pause_reason: str | None = None
    conflict_flags: list[str] = Field(default_factory=list)
    latest_events: list[TurnEvent] = Field(default_factory=list)
    timeline: list[ExecutionTimelineItem] = Field(default_factory=list)
    result: ExecutionResult | None = None
    tokens: dict[str, str | None] = Field(default_factory=dict)


class RouteDecision(BaseModel):
    route_type: RouteType
    confidence: float
    reason: str


class ScheduleDecision(BaseModel):
    stage: SchedulerStage
    reason: str
    needs_quick_plan: bool = False
    blocking_question_id: str | None = None
