"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";

import { AppTopBar } from "../components/app-top-bar";
import { AssistantLogo } from "../components/assistant-logo";
import { BottomSheet } from "../components/bottom-sheet";
import { ChatStream, ThinkingBubble } from "../components/chat-stream";
import { ClarificationPanel } from "../components/clarification-panel";
import { ComposerBar } from "../components/composer-bar";
import { ConversationDrawer } from "../components/conversation-drawer";
import { DeviceStatusBar } from "../components/device-status-bar";
import { MemberStrip } from "../components/member-strip";
import { PaymentSheet } from "../components/payment-sheet";
import { PlanSheet } from "../components/plan-sheet";
import { PlanSummaryCard } from "../components/plan-summary-card";
import {
  confirmWithPayment,
  createConversation,
  getHealth,
  inviteMember,
  listConversations,
  postGroupTurn,
} from "../lib/api";
import { sanitizeVisibleText } from "../lib/display";
import type {
  ConversationState,
  GroupTurnRequest,
  HealthResponse,
  PartialConfirmRequest,
  PaymentMode,
  TurnResponse,
} from "../lib/types";

const assistantName = "小团";
const assistantMention = "@小团";
const ownerUser = { user_id: "user_owner", display_name: "我" };

const inviteCandidates = [
  { user_id: "user_friend_1", display_name: "小王" },
  { user_id: "user_friend_2", display_name: "小李" },
  { user_id: "user_friend_3", display_name: "小陈" },
  { user_id: "user_friend_4", display_name: "小周" },
];

const landingSuggestions = [
  {
    key: "weekend_cafe",
    badge: "午",
    title: "下午出门",
    prompt: `${assistantMention} 我和 3 个朋友周末下午想出去玩，预算人均 150 左右，从西湖文化广场出发，想找能坐久一点、饭后还能逛逛的安排`,
  },
  {
    key: "dinner_walk",
    badge: "晚",
    title: "晚饭小聚",
    prompt: `${assistantMention} 周末晚上 4 个人吃饭，时间大概 18:00-21:00，人均 100-150，都从地铁沿线出发，想吃完附近散步`,
  },
  {
    key: "friends_relax",
    badge: "聚",
    title: "轻松半日",
    prompt: `${assistantMention} 这个周末想安排一个不赶时间的半日出游，4-5 个人，别太累，预算适中，大家都在目标商圈附近`,
  },
];

const partialConfirmPayload: PartialConfirmRequest = {
  accepted_nodes: ["restaurant"],
  rejected_nodes: ["activity"],
  locked_subchains: ["restaurant"],
  requested_change_scope: "activity_only",
};

const paymentIntentPattern = /(aa|a钱|我来付|我付|群主付|付款方式|支付方式)/i;
const mentionPattern = /@(?:小团|AI助手|ai助手|AI|ai|助手)/;

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [conversations, setConversations] = useState<ConversationState[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [actorUserId, setActorUserId] = useState(ownerUser.user_id);
  const [inputText, setInputText] = useState("");
  const [turnResponse, setTurnResponse] = useState<TurnResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [inviteSheetOpen, setInviteSheetOpen] = useState(false);
  const [planSheetOpen, setPlanSheetOpen] = useState(false);
  const [paymentSheetOpen, setPaymentSheetOpen] = useState(false);
  const [paymentMode, setPaymentMode] = useState<PaymentMode>("owner_pays");
  const [paymentAmount, setPaymentAmount] = useState(300);
  const [selectedPayers, setSelectedPayers] = useState<string[]>([ownerUser.user_id]);

  const activeConversation = useMemo(
    () => conversations.find((item) => item.conversation_id === activeConversationId) ?? null,
    [activeConversationId, conversations],
  );

  const latestTurn = turnResponse ?? activeConversation?.latest_turn ?? null;
  const humanMembers = activeConversation?.members.filter((member) => !member.is_ai) ?? [];
  const currentActor =
    humanMembers.find((member) => member.user_id === actorUserId) ?? humanMembers[0] ?? null;
  const directAiChat = humanMembers.length <= 1;
  const isOwnerActor = activeConversation?.owner_user_id === actorUserId;
  const currentQuestion = latestTurn?.payload.clarification ?? null;
  const mainPlan = latestTurn?.payload.main_plan ?? null;
  const fallbackPlan = latestTurn?.payload.fallback_plan ?? null;
  const explanation = latestTurn?.payload.explanation ?? null;
  const recoveryInfo = latestTurn?.payload.recovery ?? null;
  const assumptions = latestTurn?.payload.assumptions ?? [];
  const awaitingQuestion =
    latestTurn?.next_ui_action === "answer_clarification" ||
    latestTurn?.next_ui_action === "manual_confirm";
  const showClarification = !submitting && currentQuestion !== null && awaitingQuestion;
  const showPlans =
    !submitting &&
    mainPlan !== null &&
    [
      "confirm_plan",
      "partial_confirm",
      "choose_fallback",
      "hold_expiring",
      "task_paused",
      "show_result",
    ].includes(latestTurn?.next_ui_action ?? "");

  const hasConversationMessages = (activeConversation?.messages.length ?? 0) > 0;
  const showLanding = !hasConversationMessages && latestTurn === null;
  const availableInviteCandidates = inviteCandidates.filter(
    (candidate) =>
      !activeConversation?.members.some((member) => member.user_id === candidate.user_id),
  );

  useEffect(() => {
    void bootstrap();
  }, []);

  useEffect(() => {
    if (!activeConversation) {
      return;
    }

    const nextHumanMembers = activeConversation.members.filter((member) => !member.is_ai);
    if (!nextHumanMembers.some((member) => member.user_id === actorUserId)) {
      setActorUserId(activeConversation.owner_user_id);
    }

    if (paymentMode === "owner_pays") {
      setSelectedPayers([activeConversation.owner_user_id]);
      return;
    }

    if (selectedPayers.length === 0) {
      setSelectedPayers([activeConversation.owner_user_id]);
    }
  }, [activeConversation, actorUserId, paymentMode, selectedPayers.length]);

  useEffect(() => {
    if (!activeConversation?.payment) {
      return;
    }

    setPaymentMode(activeConversation.payment.mode);
    setPaymentAmount(activeConversation.payment.total_amount);
    setSelectedPayers(
      activeConversation.payment.selected_user_ids.length > 0
        ? activeConversation.payment.selected_user_ids
        : [activeConversation.owner_user_id],
    );
  }, [activeConversation?.conversation_id, activeConversation?.owner_user_id, activeConversation?.payment]);

  async function bootstrap() {
    setErrorMessage("");

    try {
      const [healthData, conversationList] = await Promise.all([
        getHealth(),
        listConversations(),
      ]);
      setHealth(healthData);

      if (conversationList.length > 0) {
        setConversations(conversationList);
        setActiveConversationId(conversationList[0].conversation_id);
        setTurnResponse(conversationList[0].latest_turn);
        return;
      }

      const created = await createConversation({
        owner_user_id: ownerUser.user_id,
        owner_name: ownerUser.display_name,
        title: "我的第一场局",
      });
      setConversations([created]);
      setActiveConversationId(created.conversation_id);
      setTurnResponse(created.latest_turn);
    } catch (error) {
      console.warn("Backend is unavailable for the landing preview.", error);
      const now = new Date().toISOString();
      const fallbackConversation: ConversationState = {
        conversation_id: "local-preview",
        title: "周末出游",
        owner_user_id: ownerUser.user_id,
        origin_hint: null,
        active_task_id: null,
        members: [
          {
            user_id: ownerUser.user_id,
            display_name: ownerUser.display_name,
            role: "owner",
            is_ai: false,
            joined_at: now,
            origin_hint: null,
          },
          {
            user_id: "ai_assistant",
            display_name: assistantName,
            role: "ai",
            is_ai: true,
            joined_at: now,
            origin_hint: null,
          },
        ],
        messages: [],
        latest_turn: null,
        payment: null,
        created_at: now,
        updated_at: now,
      };
      setConversations([fallbackConversation]);
      setActiveConversationId(fallbackConversation.conversation_id);
      setTurnResponse(null);
    }
  }

  function upsertConversation(nextConversation: ConversationState) {
    setConversations((previous) => {
      const exists = previous.some(
        (item) => item.conversation_id === nextConversation.conversation_id,
      );
      const nextList = exists
        ? previous.map((item) =>
            item.conversation_id === nextConversation.conversation_id
              ? nextConversation
              : item,
          )
        : [nextConversation, ...previous];
      return nextList.sort(
        (left, right) => right.updated_at.localeCompare(left.updated_at),
      );
    });
    setActiveConversationId(nextConversation.conversation_id);
  }

  async function handleCreateConversation() {
    setSubmitting(true);
    setErrorMessage("");
    setTurnResponse(null);
    setInputText("");
    setPlanSheetOpen(false);
    setPaymentSheetOpen(false);

    try {
      const created = await createConversation({
        owner_user_id: ownerUser.user_id,
        owner_name: ownerUser.display_name,
        title: `新会话 ${conversations.length + 1}`,
      });
      upsertConversation(created);
      setTurnResponse(null);
      setActorUserId(ownerUser.user_id);
      setDrawerOpen(false);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "新建会话失败。");
    } finally {
      setSubmitting(false);
    }
  }

  function handleSwitchConversation(conversation: ConversationState) {
    setActiveConversationId(conversation.conversation_id);
    setTurnResponse(conversation.latest_turn);
    setActorUserId(conversation.owner_user_id);
    setInputText("");
    setDrawerOpen(false);
  }

  function openPaymentSheet() {
    if (!activeConversation) {
      return;
    }

    const ownerPayerIds = [activeConversation.owner_user_id];
    if (activeConversation.payment) {
      setPaymentMode(activeConversation.payment.mode);
      setPaymentAmount(activeConversation.payment.total_amount);
      setSelectedPayers(
        activeConversation.payment.selected_user_ids.length > 0
          ? activeConversation.payment.selected_user_ids
          : ownerPayerIds,
      );
    } else {
      setPaymentMode("owner_pays");
      setPaymentAmount(mainPlan?.estimated_total_cost ?? paymentAmount);
      setSelectedPayers(ownerPayerIds);
    }

    setPlanSheetOpen(false);
    setPaymentSheetOpen(true);
  }

  async function handleInviteMember(userId: string, options?: { closeSheet?: boolean }) {
    if (!activeConversation) {
      return;
    }

    const candidate = availableInviteCandidates.find((item) => item.user_id === userId);
    if (!candidate) {
      setErrorMessage("可邀请的测试成员已经全部加入了。");
      return;
    }

    setSubmitting(true);
    setErrorMessage("");

    try {
      const updated = await inviteMember(activeConversation.conversation_id, candidate);
      upsertConversation(updated);
      if (paymentSheetOpen && paymentMode === "split_bill") {
        setSelectedPayers((previous) => {
          const nextPayers = new Set([
            ...previous,
            activeConversation.owner_user_id,
            candidate.user_id,
          ]);
          return Array.from(nextPayers);
        });
      }
      if (options?.closeSheet !== false) {
        setInviteSheetOpen(false);
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "邀请成员失败。");
    } finally {
      setSubmitting(false);
    }
  }

  async function sendGroupTurn(text: string, overrides: Partial<GroupTurnRequest> = {}) {
    if (!activeConversation || !currentActor) {
      return;
    }

    const isColdStartMessage = activeConversation.messages.length === 0 && latestTurn === null;
    const currentPendingQuestion = awaitingQuestion
      ? latestTurn?.payload.clarification?.question_id ?? null
      : null;

    const request: GroupTurnRequest = {
      text,
      actor_user_id: actorUserId,
      ui_action: "submit_text",
      is_ai_mentioned: mentionPattern.test(text),
      active_task_id: isColdStartMessage ? null : activeConversation.active_task_id,
      plan_version: isColdStartMessage
        ? null
        : latestTurn?.state_summary.plan_version ?? null,
      pending_question_id: currentPendingQuestion,
      selected_plan_id: null,
      partial_confirm: null,
      ...overrides,
    };

    setSubmitting(true);
    setErrorMessage("");

    try {
      const result = await postGroupTurn(activeConversation.conversation_id, request);
      upsertConversation(result.conversation);
      setTurnResponse(result.turn_response ?? result.conversation.latest_turn);
      if (result.error_message) {
        setErrorMessage(sanitizeVisibleText(result.error_message));
      } else if (!result.ai_triggered) {
        setErrorMessage("这条消息已发到群里；多人群里需要 @小团 或点击按钮，小团才会介入。");
      }
      setInputText("");
    } catch (error) {
      setErrorMessage(formatRequestError(error, "发送失败。"));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = inputText.trim();
    if (!text) {
      return;
    }

    if (!awaitingQuestion && mainPlan && paymentIntentPattern.test(text)) {
      openPaymentSheet();
      setInputText("");
      return;
    }

    await sendGroupTurn(text, {
      ui_action: awaitingQuestion ? "answer_clarification" : "submit_text",
      is_ai_mentioned: awaitingQuestion || directAiChat || mentionPattern.test(text),
      pending_question_id: awaitingQuestion
        ? latestTurn?.payload.clarification?.question_id ?? null
        : null,
    });
  }

  async function handleClarificationSelect(value: string, questionId: string) {
    await sendGroupTurn(value, {
      ui_action: "answer_clarification",
      is_ai_mentioned: true,
      pending_question_id: questionId,
    });
  }

  function handleConfirmPlan() {
    openPaymentSheet();
  }

  async function handlePartialConfirm() {
    await sendGroupTurn("保留餐厅，活动换一个", {
      ui_action: "partial_confirm",
      is_ai_mentioned: true,
      pending_question_id: null,
      partial_confirm: partialConfirmPayload,
    });
  }

  async function handleAcceptFallback(planId: string) {
    await sendGroupTurn("accept_fallback", {
      ui_action: "resume_task",
      is_ai_mentioned: true,
      selected_plan_id: planId,
      pending_question_id: null,
    });
  }

  async function handleResumeTask() {
    await sendGroupTurn("resume_execution", {
      ui_action: "resume_task",
      is_ai_mentioned: true,
    });
  }

  function togglePayer(userId: string) {
    if (paymentMode === "owner_pays") {
      setSelectedPayers([activeConversation?.owner_user_id ?? ownerUser.user_id]);
      return;
    }

    setSelectedPayers((previous) =>
      previous.includes(userId)
        ? previous.filter((item) => item !== userId)
        : [...previous, userId],
    );
  }

  async function handleCreatePayment() {
    if (!activeConversation || !currentActor || !mainPlan || !latestTurn) {
      return;
    }

    if (paymentMode === "split_bill" && selectedPayers.length < 2) {
      setErrorMessage("AA 至少需要两位成员参与，先邀请伙伴一起 AA。");
      return;
    }

    setSubmitting(true);
    setErrorMessage("");

    try {
      const planVersion = latestTurn.state_summary.plan_version;
      const result = await confirmWithPayment(activeConversation.conversation_id, {
        actor_user_id: actorUserId,
        mode: paymentMode,
        total_amount: paymentAmount,
        selected_user_ids:
          paymentMode === "owner_pays"
            ? [activeConversation.owner_user_id]
            : selectedPayers,
        plan_id: mainPlan.plan_id,
        plan_version: planVersion,
        idempotency_key: `${activeConversation.conversation_id}:${mainPlan.plan_id}:${planVersion}:${paymentMode}:${selectedPayers.slice().sort().join(",")}:${paymentAmount}`,
      });
      upsertConversation(result.conversation);
      setPaymentSheetOpen(false);
      setTurnResponse(result.turn_response ?? result.conversation.latest_turn);
      if (result.error_message) {
        setErrorMessage(sanitizeVisibleText(result.error_message));
      }
    } catch (error) {
      setErrorMessage(formatRequestError(error, "创建付款方案或继续执行失败。"));
    } finally {
      setSubmitting(false);
    }
  }

  function handlePrefillPrompt(prompt: string) {
    setInputText(prompt);
  }

  return (
    <main className="app-shell">
      <div className="phone-screen">
        <div className="phone-screen__inner">
          <DeviceStatusBar />

          <AppTopBar
            mode={showLanding ? "landing" : "chat"}
            brandName={assistantName}
            contextLabel={
              showLanding
                ? "先理解需求，再安排路线"
                : `${activeConversation?.title ?? "这次安排"} · ${activeConversation?.members.length ?? 2} 人同行`
            }
            onCreateConversation={handleCreateConversation}
            onOpenDrawer={() => setDrawerOpen(true)}
          />

          <section className="chat-scroll">
            {errorMessage ? <div style={errorBannerStyle}>{sanitizeVisibleText(errorMessage)}</div> : null}

            {showLanding ? (
              <LandingView onPrefillPrompt={handlePrefillPrompt} />
            ) : (
              <div style={chatLayoutStyle}>
                {activeConversation ? (
                  <MemberStrip
                    members={activeConversation.members}
                    activeActorUserId={actorUserId}
                  />
                ) : null}

                <ChatStream
                  messages={activeConversation?.messages ?? []}
                  emptyText="说一句大概想法，小团先把周末安排起草出来。"
                >
                  {submitting ? <ThinkingBubble actorName={assistantName} /> : null}

                  {showClarification && currentQuestion ? (
                    <div style={inlineAssistantCardStyle}>
                      <ClarificationPanel
                        question={currentQuestion}
                        submitting={submitting}
                        onSelect={handleClarificationSelect}
                      />
                    </div>
                  ) : null}

                  {showPlans && mainPlan ? (
                    <PlanSummaryCard
                      plan={mainPlan}
                      planVersion={latestTurn?.state_summary.plan_version ?? "v1"}
                      nextAction={latestTurn?.next_ui_action ?? "show_result"}
                      assumptions={assumptions}
                      confirmDisabled={submitting || !isOwnerActor}
                      onOpenDetails={() => setPlanSheetOpen(true)}
                      onConfirmPlan={handleConfirmPlan}
                    />
                  ) : null}

                  {recoveryInfo ? (
                    <div style={noticeCardStyle("warning")}>
                      <strong>恢复提示</strong>
                      <div style={{ marginTop: 6 }}>{sanitizeVisibleText(recoveryInfo.message)}</div>
                    </div>
                  ) : null}

                  {activeConversation?.payment ? (
                    <div style={noticeCardStyle("success")}>
                      <strong>
                        当前付款方式：
                        {activeConversation.payment.mode === "owner_pays"
                          ? "我自己付"
                          : "AA 分摊"}
                      </strong>
                      <div style={{ marginTop: 6, lineHeight: 1.7 }}>
                        状态：{sanitizeVisibleText(activeConversation.payment.status)}，7 天未完成会自动取消。
                      </div>
                      <button
                        type="button"
                        style={ghostLinkButtonStyle}
                        onClick={openPaymentSheet}
                      >
                        查看付款详情
                      </button>
                    </div>
                  ) : null}
                </ChatStream>
              </div>
            )}
          </section>

          <div className="footer-stack">
            <ComposerBar
              text={inputText}
              submitting={submitting}
              awaitingQuestion={awaitingQuestion}
              directAiChat={directAiChat}
              actorName={currentActor?.display_name ?? ownerUser.display_name}
              assistantMention={assistantMention}
              onChange={setInputText}
              onSubmit={handleSubmit}
              onOpenInvite={() => setInviteSheetOpen(true)}
            />
          </div>

          <ConversationDrawer
            open={drawerOpen}
            submitting={submitting}
            health={health}
            conversations={conversations}
            activeConversationId={activeConversationId}
            currentActorUserId={actorUserId}
            humanMembers={humanMembers}
            onClose={() => setDrawerOpen(false)}
            onCreateConversation={handleCreateConversation}
            onSwitchConversation={handleSwitchConversation}
            onActorChange={setActorUserId}
          />

          <BottomSheet
            open={inviteSheetOpen}
            title="邀请成员"
            subtitle="让朋友补充口味、预算、时间和出发地。"
            onClose={() => setInviteSheetOpen(false)}
          >
            <div style={{ display: "grid", gap: 10 }}>
              {availableInviteCandidates.length > 0 ? (
                availableInviteCandidates.map((candidate) => (
                  <button
                    key={candidate.user_id}
                    type="button"
                    disabled={submitting}
                    onClick={() => void handleInviteMember(candidate.user_id)}
                    style={sheetOptionButtonStyle}
                  >
                    <div style={sheetOptionInfoStyle}>
                      <div style={sheetOptionAvatarStyle}>
                        {candidate.display_name.slice(0, 1)}
                      </div>
                      <div style={{ display: "grid", gap: 3 }}>
                        <strong>{candidate.display_name}</strong>
                        <span style={{ color: "#8b8278", fontSize: 12 }}>
                          加入后可继续补充偏好。
                        </span>
                      </div>
                    </div>
                    <span style={sheetOptionTagStyle}>加入</span>
                  </button>
                ))
              ) : (
                <p style={sheetEmptyTextStyle}>可邀请的测试成员都已经加入当前群了。</p>
              )}
            </div>
          </BottomSheet>

          <PlanSheet
            open={planSheetOpen}
            mainPlan={mainPlan}
            fallbackPlan={fallbackPlan}
            explanation={explanation}
            assumptions={assumptions}
            recoveryInfo={recoveryInfo}
            nextAction={latestTurn?.next_ui_action ?? "show_result"}
            planVersion={latestTurn?.state_summary.plan_version ?? "v1"}
            isOwnerActor={Boolean(isOwnerActor)}
            submitting={submitting}
            onClose={() => setPlanSheetOpen(false)}
            onConfirmPlan={handleConfirmPlan}
            onPartialConfirm={handlePartialConfirm}
            onOpenPayment={openPaymentSheet}
            onResumeTask={handleResumeTask}
            onAcceptFallback={handleAcceptFallback}
          />

          <PaymentSheet
            open={paymentSheetOpen}
            mode={paymentMode}
            amount={paymentAmount}
            selectedPayers={selectedPayers}
            members={humanMembers}
            ownerUserId={activeConversation?.owner_user_id ?? ownerUser.user_id}
            activePayment={activeConversation?.payment ?? null}
            inviteCandidates={availableInviteCandidates}
            submitting={submitting}
            isOwnerActor={Boolean(isOwnerActor)}
            onClose={() => setPaymentSheetOpen(false)}
            onModeChange={setPaymentMode}
            onAmountChange={setPaymentAmount}
            onTogglePayer={togglePayer}
            onInviteMember={(userId) => void handleInviteMember(userId, { closeSheet: false })}
            onSubmit={handleCreatePayment}
          />
        </div>
      </div>
    </main>
  );
}

function formatRequestError(error: unknown, fallback: string) {
  if (error instanceof TypeError) {
    return "服务暂时不可用，请确认前后端都已经启动。";
  }
  if (error instanceof Error) {
    return sanitizeVisibleText(error.message);
  }
  return fallback;
}

function LandingView({
  onPrefillPrompt,
}: {
  onPrefillPrompt: (prompt: string) => void;
}) {
  return (
    <div style={landingWrapStyle}>
      <div style={landingCopyStyle}>
        <div style={landingBrandLockupStyle}>
          <AssistantLogo size={46} />
          <div style={landingBrandTextStyle}>
            <div style={landingBrandEyebrowStyle}>周末出游助手</div>
            <div style={landingBrandNameStyle}>小团</div>
          </div>
        </div>
        <p style={landingKickerStyle}>人数、时间、预算、口味、出发地，先说个大概</p>
        <h1 style={landingTitleStyle}>周末去哪吃喝玩？</h1>
      </div>

      <div style={landingSuggestionStackStyle}>
        {landingSuggestions.map((suggestion) => (
          <button
            key={suggestion.key}
            type="button"
            onClick={() => onPrefillPrompt(suggestion.prompt)}
            onMouseEnter={() => onPrefillPrompt(suggestion.prompt)}
            style={landingSuggestionButtonStyle}
          >
            <span style={landingSuggestionBadgeStyle}>{suggestion.badge}</span>
            <span style={landingSuggestionTextStyle}>
              <strong>{suggestion.title}</strong>
            </span>
            <span style={landingSuggestionArrowStyle}>→</span>
          </button>
        ))}
      </div>
    </div>
  );
}

const chatLayoutStyle = {
  display: "grid",
  gap: 14,
} as const;

const landingWrapStyle = {
  position: "relative",
  display: "grid",
  gap: 16,
  minHeight: "100%",
  paddingTop: 0,
  animation: "fade-up-soft 560ms ease-out",
} as const;

const landingCopyStyle = {
  display: "grid",
  gap: 8,
  marginTop: 52,
  position: "relative",
  zIndex: 1,
} as const;

const landingBrandLockupStyle = {
  display: "grid",
  gridTemplateColumns: "46px minmax(0, 1fr)",
  gap: 10,
  alignItems: "center",
} as const;

const landingBrandTextStyle = {
  display: "grid",
  gap: 4,
} as const;

const landingBrandEyebrowStyle = {
  color: "#9d856e",
  fontSize: 10,
  fontWeight: 700,
  letterSpacing: "0.1em",
} as const;

const landingBrandNameStyle = {
  color: "#191511",
  fontSize: 20,
  fontWeight: 760,
  letterSpacing: 0,
} as const;

const landingKickerStyle = {
  margin: 0,
  color: "#ff6a1f",
  fontSize: 11,
  fontWeight: 720,
  letterSpacing: 0,
} as const;

const landingTitleStyle = {
  margin: 0,
  fontSize: 25,
  lineHeight: 1.12,
  color: "#191511",
  letterSpacing: 0,
  fontWeight: 820,
} as const;

const landingSuggestionStackStyle = {
  display: "grid",
  gap: 8,
  position: "relative",
  zIndex: 1,
} as const;

const landingSuggestionButtonStyle = {
  display: "grid",
  gridTemplateColumns: "28px minmax(0, 1fr) 12px",
  gap: 10,
  alignItems: "center",
  border: "1px solid rgba(25, 21, 17, 0.045)",
  borderRadius: 18,
  padding: "10px 12px",
  background:
    "linear-gradient(180deg, rgba(255,255,255,0.82) 0%, rgba(255,250,245,0.68) 100%)",
  boxShadow:
    "0 10px 20px rgba(38, 25, 11, 0.035), inset 0 1px 0 rgba(255,255,255,0.76)",
  textAlign: "left",
  color: "#2a241e",
  cursor: "pointer",
  animation: "fade-up-soft 520ms ease-out",
} as const;

const landingSuggestionBadgeStyle = {
  width: 28,
  height: 28,
  borderRadius: 10,
  display: "grid",
  placeItems: "center",
  background:
    "linear-gradient(145deg, #fff6df 0%, #ffd84d 48%, #ff8a2a 100%)",
  color: "#6a3a13",
  fontSize: 12,
  fontWeight: 780,
  boxShadow: "inset 0 1px 1px rgba(255,255,255,0.72)",
} as const;

const landingSuggestionTextStyle = {
  display: "grid",
  gap: 0,
  minWidth: 0,
  fontSize: 14,
  fontWeight: 720,
} as const;

const landingSuggestionArrowStyle = {
  color: "#b79a7e",
  fontSize: 11,
  fontWeight: 720,
  justifySelf: "end",
} as const;

const inlineAssistantCardStyle = {
  display: "grid",
  gap: 12,
  padding: 20,
  borderRadius: 28,
  background: "linear-gradient(180deg, #fffdf9 0%, #fff5ec 100%)",
  border: "1px solid rgba(255, 106, 42, 0.12)",
  boxShadow: "0 20px 38px rgba(101, 67, 33, 0.09)",
  animation: "fade-up-soft 420ms ease-out",
} as const;

function noticeCardStyle(tone: "warning" | "success") {
  return {
    display: "grid",
    gap: 4,
    padding: "16px 18px",
    borderRadius: 22,
    background:
      tone === "warning"
        ? "linear-gradient(180deg, #fff9f1 0%, #fff4e8 100%)"
        : "linear-gradient(180deg, #f4fff8 0%, #ecfbf2 100%)",
    border:
      tone === "warning"
        ? "1px solid rgba(255, 148, 84, 0.16)"
        : "1px solid rgba(43, 167, 91, 0.14)",
    color: tone === "warning" ? "#9a5b18" : "#1f7a45",
  } as const;
}

const errorBannerStyle = {
  padding: "9px 12px",
  borderRadius: 14,
  background: "rgba(255, 241, 242, 0.72)",
  border: "1px solid rgba(244, 63, 94, 0.16)",
  color: "#be123c",
  fontSize: 12,
  lineHeight: 1.45,
  marginBottom: 8,
} as const;

const ghostLinkButtonStyle = {
  justifySelf: "start",
  border: "none",
  padding: 0,
  background: "transparent",
  color: "inherit",
  textDecoration: "underline",
  cursor: "pointer",
  fontWeight: 700,
} as const;

const sheetOptionButtonStyle = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  gap: 10,
  alignItems: "center",
  border: "1px solid rgba(20, 36, 77, 0.06)",
  borderRadius: 20,
  padding: "12px 13px",
  background: "linear-gradient(180deg, #ffffff 0%, #fffaf5 100%)",
  textAlign: "left",
  cursor: "pointer",
  color: "#1e1e1e",
  boxShadow: "0 10px 18px rgba(34, 24, 11, 0.03)",
} as const;

const sheetOptionInfoStyle = {
  display: "grid",
  gridTemplateColumns: "32px minmax(0, 1fr)",
  gap: 10,
  alignItems: "center",
} as const;

const sheetOptionAvatarStyle = {
  width: 32,
  height: 32,
  borderRadius: "50%",
  display: "grid",
  placeItems: "center",
  background: "linear-gradient(180deg, #fff7f0 0%, #fff0e2 100%)",
  color: "#ff6a2a",
  fontSize: 13,
  fontWeight: 800,
  border: "1px solid rgba(255, 166, 107, 0.14)",
} as const;

const sheetOptionTagStyle = {
  display: "inline-flex",
  alignItems: "center",
  borderRadius: 999,
  padding: "7px 9px",
  background: "#fff2e8",
  color: "#ff6a2a",
  fontSize: 12,
  fontWeight: 700,
} as const;

const sheetEmptyTextStyle = {
  margin: 0,
  color: "#5b6477",
  lineHeight: 1.7,
} as const;
