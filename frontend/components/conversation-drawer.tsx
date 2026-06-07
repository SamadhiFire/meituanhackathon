import type { CSSProperties } from "react";

import { AssistantLogo } from "./assistant-logo";
import type {
  ConversationMember,
  ConversationState,
  HealthResponse,
} from "../lib/types";

type ConversationDrawerProps = {
  open: boolean;
  submitting: boolean;
  health: HealthResponse | null;
  conversations: ConversationState[];
  activeConversationId: string | null;
  currentActorUserId: string;
  humanMembers: ConversationMember[];
  onClose: () => void;
  onCreateConversation: () => void;
  onSwitchConversation: (conversation: ConversationState) => void;
  onActorChange: (userId: string) => void;
};

export function ConversationDrawer({
  open,
  submitting,
  health: _health,
  conversations,
  activeConversationId,
  currentActorUserId,
  humanMembers,
  onClose,
  onCreateConversation,
  onSwitchConversation,
  onActorChange,
}: ConversationDrawerProps) {
  if (!open) {
    return null;
  }

  const activeConversation = conversations.find(
    (conversation) => conversation.conversation_id === activeConversationId,
  );

  return (
    <div className="overlay" onClick={onClose}>
      <aside
        className="drawer-panel"
        role="dialog"
        aria-modal="true"
        aria-label="会话与设置"
        onClick={(event) => event.stopPropagation()}
      >
        <div style={drawerContentStyle}>
          <header style={headerStyle}>
            <div style={brandRowStyle}>
              <AssistantLogo size={42} />
              <div style={headerCopyStyle}>
                <h2 style={titleStyle}>会话与设置</h2>
                <p style={subtitleStyle}>切换群聊、发言身份，或开启一场新的安排。</p>
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label="关闭会话与设置"
              style={closeButtonStyle}
            >
              <CloseIcon />
            </button>
          </header>

          {activeConversation ? (
            <section style={sectionStyle}>
              <div style={sectionTitleStyle}>当前会话</div>
              <button
                type="button"
                onClick={() => onSwitchConversation(activeConversation)}
                style={summaryCardStyle}
              >
                <div style={cardHeaderRowStyle}>
                  <div style={summaryTitleStyle}>{activeConversation.title}</div>
                  <span style={statusPillStyle(Boolean(activeConversation.active_task_id))}>
                    {activeConversation.active_task_id ? "进行中" : "待开始"}
                  </span>
                </div>
                <div style={summaryMetaStyle}>
                  {activeConversation.members.length} 人同行
                  <span style={metaDotStyle} />
                  {activeConversation.active_task_id ? "任务已开启" : "任务未开启"}
                </div>
              </button>
            </section>
          ) : null}

          <section style={sectionStyle}>
            <div style={sectionTitleStyle}>当前由谁发言</div>
            <div style={speakerListStyle}>
              {humanMembers.map((member) => {
                const active = member.user_id === currentActorUserId;
                return (
                  <button
                    key={member.user_id}
                    type="button"
                    onClick={() => onActorChange(member.user_id)}
                    style={speakerButtonStyle(active)}
                  >
                    <span style={speakerIdentityStyle}>
                      <span style={speakerAvatarStyle(active)}>
                        {member.display_name.slice(0, 1)}
                      </span>
                      <span style={speakerNameBlockStyle}>
                        <span style={speakerNameStyle}>{member.display_name}</span>
                        {member.role === "owner" ? (
                          <span style={speakerRoleStyle}>发起人</span>
                        ) : null}
                        {member.origin_hint ? (
                          <span style={speakerOriginStyle}>从 {member.origin_hint}</span>
                        ) : null}
                      </span>
                    </span>
                    {active ? <span style={speakerCurrentTagStyle}>当前</span> : null}
                  </button>
                );
              })}
            </div>
          </section>

          <section style={sectionStyle}>
            <div style={sectionTitleRowStyle}>
              <div style={sectionTitleStyle}>历史会话</div>
              <button
                type="button"
                disabled={submitting}
                onClick={onCreateConversation}
                aria-label="新建会话"
                style={createButtonStyle(submitting)}
              >
                <PlusIcon />
              </button>
            </div>

            <div style={conversationListStyle}>
              {conversations.map((conversation) => {
                const isActive = conversation.conversation_id === activeConversationId;
                return (
                  <button
                    key={conversation.conversation_id}
                    type="button"
                    onClick={() => onSwitchConversation(conversation)}
                    style={conversationButtonStyle(isActive)}
                  >
                    <div style={conversationTextWrapStyle}>
                      <strong style={conversationTitleStyle}>{conversation.title}</strong>
                      <span style={conversationMetaStyle}>
                        {conversation.members.length} 人
                        <span style={metaDotStyle} />
                        最近更新 {formatConversationTime(conversation.updated_at)}
                      </span>
                    </div>
                    <span style={chevronWrapStyle(isActive)}>
                      <ChevronRightIcon />
                    </span>
                  </button>
                );
              })}
            </div>
          </section>
        </div>
      </aside>
    </div>
  );
}

function formatConversationTime(value: string) {
  const timestamp = new Date(value);

  if (Number.isNaN(timestamp.getTime())) {
    return value.replace("T", " ").slice(0, 16);
  }

  const now = new Date();
  const sameDay =
    timestamp.getFullYear() === now.getFullYear() &&
    timestamp.getMonth() === now.getMonth() &&
    timestamp.getDate() === now.getDate();
  const timeText = new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(timestamp);

  if (sameDay) {
    return `今天 ${timeText}`;
  }

  if (timestamp.getFullYear() === now.getFullYear()) {
    return `${timestamp.getMonth() + 1}月${timestamp.getDate()}日 ${timeText}`;
  }

  return `${timestamp.getFullYear()}年${timestamp.getMonth() + 1}月${timestamp.getDate()}日 ${timeText}`;
}

function CloseIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      width="16"
      height="16"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M8.25 8.25 15.75 15.75" />
      <path d="M15.75 8.25 8.25 15.75" />
      <circle cx="12" cy="12" r="9" />
    </svg>
  );
}

function PlusIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 20 20"
      width="15"
      height="15"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
    >
      <path d="M10 4.5v11" />
      <path d="M4.5 10h11" />
    </svg>
  );
}

function ChevronRightIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 20 20"
      width="14"
      height="14"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="m7 4.75 5.25 5.25L7 15.25" />
    </svg>
  );
}

const drawerContentStyle: CSSProperties = {
  display: "grid",
  gap: 18,
  padding: "22px 20px 28px",
};

const headerStyle: CSSProperties = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  gap: 14,
  alignItems: "start",
  paddingBottom: 6,
};

const brandRowStyle: CSSProperties = {
  display: "grid",
  gridTemplateColumns: "42px minmax(0, 1fr)",
  gap: 14,
  alignItems: "center",
  minWidth: 0,
};

const headerCopyStyle: CSSProperties = {
  display: "grid",
  gap: 8,
  minWidth: 0,
};

const titleStyle: CSSProperties = {
  margin: 0,
  fontSize: 26,
  lineHeight: 1.1,
  color: "#111114",
  fontWeight: 700,
};

const subtitleStyle: CSSProperties = {
  margin: 0,
  color: "#7d7469",
  fontSize: 15,
  lineHeight: 1.7,
};

const closeButtonStyle: CSSProperties = {
  width: 28,
  height: 28,
  border: "none",
  borderRadius: "50%",
  display: "grid",
  placeItems: "center",
  background: "rgba(118, 118, 128, 0.12)",
  color: "rgba(60, 60, 67, 0.72)",
  cursor: "pointer",
  boxShadow: "inset 0 1px 0 rgba(255,255,255,0.42)",
  backdropFilter: "blur(18px)",
  WebkitBackdropFilter: "blur(18px)",
};

const sectionStyle: CSSProperties = {
  display: "grid",
  gap: 12,
  padding: "16px 16px 14px",
  borderRadius: 24,
  background: "rgba(255, 252, 248, 0.48)",
  border: "1px solid rgba(255, 255, 255, 0.48)",
  boxShadow:
    "0 14px 28px rgba(43, 33, 19, 0.06), inset 0 1px 0 rgba(255,255,255,0.65)",
  backdropFilter: "blur(26px)",
  WebkitBackdropFilter: "blur(26px)",
};

const sectionTitleStyle: CSSProperties = {
  color: "#3a3a3c",
  fontSize: 13,
  lineHeight: 1.25,
  fontWeight: 500,
};

const cardHeaderRowStyle: CSSProperties = {
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: 12,
};

function statusPillStyle(active: boolean): CSSProperties {
  return {
    flexShrink: 0,
    borderRadius: 999,
    padding: "4px 9px",
    background: active ? "rgba(255, 122, 26, 0.12)" : "rgba(118, 118, 128, 0.12)",
    color: active ? "#ff6a2a" : "#6e6e73",
    fontSize: 11,
    fontWeight: 500,
    lineHeight: 1.2,
  };
}

const summaryCardStyle: CSSProperties = {
  display: "grid",
  gap: 10,
  width: "100%",
  padding: "18px 18px 16px",
  border: "1px solid rgba(255, 255, 255, 0.54)",
  borderRadius: 22,
  background:
    "linear-gradient(180deg, rgba(255,255,255,0.5) 0%, rgba(255,249,243,0.38) 100%)",
  textAlign: "left",
  color: "#111114",
  cursor: "pointer",
  boxShadow:
    "0 10px 22px rgba(52, 39, 21, 0.05), inset 0 1px 0 rgba(255,255,255,0.72)",
  backdropFilter: "blur(24px)",
  WebkitBackdropFilter: "blur(24px)",
};

const summaryTitleStyle: CSSProperties = {
  color: "#171717",
  fontSize: 17,
  lineHeight: 1.3,
  fontWeight: 600,
};

const summaryMetaStyle: CSSProperties = {
  display: "flex",
  alignItems: "center",
  flexWrap: "wrap",
  gap: 8,
  color: "#7b7267",
  fontSize: 13,
  lineHeight: 1.45,
};

const metaDotStyle: CSSProperties = {
  width: 3,
  height: 3,
  borderRadius: "50%",
  background: "rgba(125, 116, 105, 0.5)",
  flexShrink: 0,
};

const speakerListStyle: CSSProperties = {
  display: "grid",
  gap: 10,
};

function speakerButtonStyle(active: boolean): CSSProperties {
  return {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12,
    width: "100%",
    padding: "12px 14px",
    borderRadius: 20,
    border: `1px solid ${
      active ? "rgba(255, 122, 26, 0.14)" : "rgba(60, 60, 67, 0.08)"
    }`,
    background: active
      ? "rgba(255, 248, 241, 0.62)"
      : "rgba(255, 255, 255, 0.42)",
    color: "#171717",
    cursor: "pointer",
    textAlign: "left",
    boxShadow: active
      ? "0 10px 22px rgba(255, 122, 26, 0.06)"
      : "0 8px 18px rgba(43, 33, 19, 0.03)",
    backdropFilter: "blur(20px)",
    WebkitBackdropFilter: "blur(20px)",
  };
}

const speakerIdentityStyle: CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 12,
  minWidth: 0,
};

function speakerAvatarStyle(active: boolean): CSSProperties {
  return {
    width: 28,
    height: 28,
    borderRadius: "50%",
    display: "grid",
    placeItems: "center",
    background: active
      ? "linear-gradient(180deg, #ff8d5b 0%, #ff6a2a 100%)"
      : "rgba(118, 118, 128, 0.14)",
    color: active ? "#ffffff" : "#4d4d52",
    fontSize: 12,
    fontWeight: 600,
    flexShrink: 0,
    boxShadow: active ? "0 8px 18px rgba(255, 106, 42, 0.18)" : "none",
  };
}

const speakerNameBlockStyle: CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 8,
  minWidth: 0,
  flexWrap: "wrap",
};

const speakerNameStyle: CSSProperties = {
  fontSize: 16,
  lineHeight: 1.3,
  fontWeight: 600,
  color: "#171717",
};

const speakerRoleStyle: CSSProperties = {
  color: "#8e8e93",
  fontSize: 12,
  lineHeight: 1.2,
  fontWeight: 500,
};

const speakerOriginStyle: CSSProperties = {
  color: "#a36d36",
  fontSize: 12,
  lineHeight: 1.2,
  fontWeight: 500,
};

const speakerCurrentTagStyle: CSSProperties = {
  flexShrink: 0,
  borderRadius: 999,
  padding: "5px 9px",
  background: "rgba(118, 118, 128, 0.12)",
  color: "#6e6e73",
  fontSize: 11,
  lineHeight: 1.2,
  fontWeight: 500,
};

const sectionTitleRowStyle: CSSProperties = {
  display: "flex",
  justifyContent: "space-between",
  gap: 10,
  alignItems: "center",
};

function createButtonStyle(disabled: boolean): CSSProperties {
  return {
    width: 28,
    height: 28,
    border: "none",
    borderRadius: "50%",
    display: "grid",
    placeItems: "center",
    background: disabled ? "rgba(142, 142, 147, 0.16)" : "rgba(118, 118, 128, 0.12)",
    color: disabled ? "rgba(110, 110, 115, 0.5)" : "#6e6e73",
    cursor: disabled ? "not-allowed" : "pointer",
    boxShadow: "inset 0 1px 0 rgba(255,255,255,0.42)",
    backdropFilter: "blur(18px)",
    WebkitBackdropFilter: "blur(18px)",
  };
}

const conversationListStyle: CSSProperties = {
  display: "grid",
  gap: 10,
};

function conversationButtonStyle(active: boolean): CSSProperties {
  return {
    display: "grid",
    gridTemplateColumns: "minmax(0, 1fr) auto",
    gap: 12,
    alignItems: "center",
    width: "100%",
    border: `1px solid ${
      active ? "rgba(255, 122, 26, 0.14)" : "rgba(255, 255, 255, 0.5)"
    }`,
    borderRadius: 22,
    padding: "16px 16px 15px",
    background: active
      ? "linear-gradient(180deg, rgba(255,248,241,0.62) 0%, rgba(255,243,235,0.5) 100%)"
      : "linear-gradient(180deg, rgba(255,255,255,0.46) 0%, rgba(255,250,245,0.34) 100%)",
    textAlign: "left",
    cursor: "pointer",
    color: "#171717",
    boxShadow: active
      ? "0 12px 24px rgba(255, 122, 26, 0.06)"
      : "0 9px 20px rgba(43, 33, 19, 0.03)",
    backdropFilter: "blur(22px)",
    WebkitBackdropFilter: "blur(22px)",
  };
}

const conversationTextWrapStyle: CSSProperties = {
  display: "grid",
  gap: 7,
  minWidth: 0,
};

const conversationTitleStyle: CSSProperties = {
  display: "block",
  fontSize: 17,
  lineHeight: 1.3,
  fontWeight: 600,
};

const conversationMetaStyle: CSSProperties = {
  display: "flex",
  alignItems: "center",
  flexWrap: "wrap",
  gap: 8,
  color: "#7b7267",
  fontSize: 13,
  lineHeight: 1.45,
};

function chevronWrapStyle(active: boolean): CSSProperties {
  return {
    display: "grid",
    placeItems: "center",
    width: 24,
    height: 24,
    color: active ? "rgba(255, 106, 42, 0.9)" : "rgba(60, 60, 67, 0.38)",
    flexShrink: 0,
  };
}
