export const UI_ACTIONS = [
  "submit_text",
  "answer_clarification",
  "confirm_plan",
  "partial_confirm",
  "resume_task",
] as const;

export const NEXT_UI_ACTIONS = [
  "answer_clarification",
  "confirm_plan",
  "partial_confirm",
  "manual_confirm",
  "hold_expiring",
  "choose_fallback",
  "task_paused",
  "resume_task",
  "show_result",
] as const;

export type UIAction = (typeof UI_ACTIONS)[number];
export type NextUIAction = (typeof NEXT_UI_ACTIONS)[number];

export type PartialConfirmRequest = {
  accepted_nodes: string[];
  rejected_nodes: string[];
  locked_subchains: string[];
  requested_change_scope: string;
};

export type TurnRequest = {
  text: string;
  ui_action: UIAction;
  active_task_id: string | null;
  plan_version: string | null;
  pending_question_id: string | null;
  selected_plan_id?: string | null;
  partial_confirm?: PartialConfirmRequest | null;
};

export type StateSummary = {
  session_id: string;
  active_task_id: string;
  plan_version: string;
  router_confidence: number;
  replan_count: number;
  execution_status: string;
  expires_at: string | null;
  renew_count: number;
  uncertain_count: number;
  pause_reason: string | null;
  chaos_mode: boolean;
};

export type TurnEvent = {
  type: string;
  message: string;
  timestamp: string;
};

export type ClarificationOption = {
  id: string;
  label: string;
  value: string;
};

export type ClarificationQuestion = {
  question_id: string;
  title: string;
  prompt: string;
  options: ClarificationOption[];
  allow_skip: boolean;
};

export type PlanStop = {
  kind: string;
  name: string;
  area: string;
  duration_minutes: number;
  price_band: string;
  is_indoor: boolean;
  entity_id?: string | null;
  source_domain?: string | null;
  subtype?: string | null;
};

export type PlanCard = {
  plan_id: string;
  title: string;
  display_title?: string | null;
  summary: string;
  target_group: string;
  budget_band: string;
  estimated_total_cost: number;
  total_distance_km: number;
  distance_scope: "route_inner" | "origin_aware";
  route_fit_label: string;
  origin_fit_score?: number | null;
  origin_notes: string[];
  reasons: string[];
  stops: PlanStop[];
};

export type PlanExplanation = {
  main_reasons: string[];
  fallback_tradeoffs: string[];
};

export type ConflictFlag = {
  field: string;
  old_value: string | null;
  new_value: string | null;
  reason: string;
  requires_clarification: boolean;
};

export type ConstraintChange = {
  field: string;
  old_value: string | null;
  new_value: string | null;
  source: string;
  timestamp: string;
};

export type ExecutionTimelineItem = {
  step: string;
  status: string;
  message: string;
  timestamp: string;
  code: string | null;
  attempt: number;
};

export type ExecutionResult = {
  reservation_token: string | null;
  expires_at: string | null;
  order_id: string | null;
  booking_id: string | null;
  queue_id: string | null;
  failure_code: string | null;
  pause_reason: string | null;
  recovery_action: string | null;
};

export type RecoveryPayload = {
  action: string;
  message: string;
  next_ui_action: NextUIAction;
  pause_reason: string | null;
  failure_code: string | null;
};

export type TurnPayload = {
  route_type: string | null;
  clarification: ClarificationQuestion | null;
  main_plan: PlanCard | null;
  fallback_plan: PlanCard | null;
  explanation: PlanExplanation | null;
  assumptions: string[];
  accepted_nodes: string[];
  rejected_nodes: string[];
  locked_subchains: string[];
  requested_change_scope: string | null;
  scenario_id: string | null;
  chaos_mode: boolean;
  chaos_profile: string | null;
  conflict_flags: ConflictFlag[];
  change_history: ConstraintChange[];
  execution_timeline: ExecutionTimelineItem[];
  execution_result: ExecutionResult | null;
  recovery: RecoveryPayload | null;
  mock_results?: Record<string, unknown> | null;
};

export type TurnResponse = {
  assistant_message: string;
  state_summary: StateSummary;
  next_ui_action: NextUIAction;
  payload: TurnPayload;
  events: TurnEvent[];
};

export type ParticipantRole = "owner" | "member" | "ai";

export type PaymentMode = "owner_pays" | "split_bill";

export type PaymentStatus = "not_started" | "pending" | "paid" | "cancelled" | "expired";

export type SplitParticipantStatus = "pending" | "paid" | "excluded";

export type ConversationMember = {
  user_id: string;
  display_name: string;
  role: ParticipantRole;
  is_ai: boolean;
  joined_at: string;
  origin_hint?: string | null;
};

export type GroupMessage = {
  message_id: string;
  conversation_id: string;
  actor_user_id: string;
  actor_name: string;
  content: string;
  is_ai_mentioned: boolean;
  created_at: string;
};

export type PaymentSplitParticipant = {
  user_id: string;
  display_name: string;
  amount: number;
  status: SplitParticipantStatus;
};

export type PaymentSplitState = {
  payment_id: string;
  conversation_id: string;
  mode: PaymentMode;
  total_amount: number;
  plan_id: string | null;
  plan_version: string | null;
  idempotency_key: string | null;
  selected_user_ids: string[];
  participants: PaymentSplitParticipant[];
  status: PaymentStatus;
  created_at: string;
  payment_expires_at: string;
};

export type ConversationState = {
  conversation_id: string;
  title: string;
  owner_user_id: string;
  origin_hint?: string | null;
  active_task_id: string | null;
  members: ConversationMember[];
  messages: GroupMessage[];
  latest_turn: TurnResponse | null;
  payment: PaymentSplitState | null;
  created_at: string;
  updated_at: string;
};

export type CreateConversationRequest = {
  owner_user_id: string;
  owner_name: string;
  title?: string | null;
};

export type InviteMemberRequest = {
  user_id?: string | null;
  display_name: string;
};

export type GroupTurnRequest = {
  text: string;
  actor_user_id: string;
  ui_action: UIAction;
  is_ai_mentioned: boolean;
  active_task_id: string | null;
  plan_version: string | null;
  pending_question_id: string | null;
  selected_plan_id?: string | null;
  partial_confirm?: PartialConfirmRequest | null;
};

export type GroupTurnResponse = {
  conversation: ConversationState;
  turn_response: TurnResponse | null;
  ai_triggered: boolean;
  error_message: string | null;
};

export type CreatePaymentSplitRequest = {
  actor_user_id: string;
  mode: PaymentMode;
  total_amount: number;
  selected_user_ids: string[];
  plan_id?: string | null;
  plan_version?: string | null;
  idempotency_key?: string | null;
};

export type PaymentSplitResponse = {
  conversation: ConversationState;
  payment: PaymentSplitState;
};

export type ConfirmWithPaymentResponse = {
  conversation: ConversationState;
  payment: PaymentSplitState;
  turn_response: TurnResponse | null;
  ai_triggered: boolean;
  error_message: string | null;
};

export type HealthResponse = {
  status: string;
  app_name: string;
  version: string;
};
