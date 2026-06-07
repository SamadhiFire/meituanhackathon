import type { ReactNode } from "react";

import { AssistantLogo } from "./assistant-logo";
import { sanitizeVisibleText } from "../lib/display";
import type { GroupMessage } from "../lib/types";

type ChatStreamProps = {
  messages: GroupMessage[];
  emptyText: string;
  children?: ReactNode;
};

type ChatBubbleProps = {
  actorName: string;
  content: string;
  isAi: boolean;
};

export function ChatStream({ messages, emptyText, children }: ChatStreamProps) {
  const hasContent = messages.length > 0 || Boolean(children);

  return (
    <div style={streamStyle}>
      {!hasContent ? (
        <div style={emptyStateStyle}>{emptyText}</div>
      ) : (
        <>
          {messages.map((message) => (
            <ChatBubble
              key={message.message_id}
              actorName={message.actor_name}
              content={message.content}
              isAi={message.actor_user_id === "ai_assistant"}
            />
          ))}
          {children}
        </>
      )}
    </div>
  );
}

export function ChatBubble({ actorName, content, isAi }: ChatBubbleProps) {
  const showName = isAi || actorName.length > 1;
  const displayName = isAi ? "小团" : actorName;

  return (
    <div
      style={{
        display: "grid",
        justifyItems: isAi ? "start" : "end",
        gap: 6,
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 8,
          flexDirection: isAi ? "row" : "row-reverse",
        }}
      >
        {isAi ? (
          <AssistantLogo size={28} />
        ) : (
          <div style={avatarStyle}>{actorName.slice(0, 1)}</div>
        )}
        {showName ? <div style={nameStyle(isAi)}>{displayName}</div> : null}
      </div>

      <div style={bubbleStyle(isAi)}>{sanitizeVisibleText(content)}</div>
    </div>
  );
}

export function ThinkingBubble({ actorName }: { actorName: string }) {
  return (
    <div style={{ display: "grid", justifyItems: "start", gap: 6 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <AssistantLogo size={28} />
        <div style={nameStyle(true)}>{actorName}</div>
      </div>
      <div style={{ ...bubbleStyle(true), ...thinkingBubbleStyle }}>
        <span>正在整理</span>
        <span style={dotsStyle} aria-hidden="true">
          <span style={dotStyle} />
          <span style={{ ...dotStyle, animationDelay: "120ms" }} />
          <span style={{ ...dotStyle, animationDelay: "240ms" }} />
        </span>
      </div>
    </div>
  );
}

const streamStyle = {
  display: "grid",
  gap: 14,
} as const;

const emptyStateStyle = {
  padding: 15,
  borderRadius: 22,
  background: "rgba(255,255,255,0.86)",
  border: "1px solid rgba(23, 23, 23, 0.06)",
  color: "#6d6d6d",
  fontSize: 13,
  lineHeight: 1.65,
} as const;

const avatarStyle = {
  width: 28,
  height: 28,
  borderRadius: "50%",
  display: "grid",
  placeItems: "center",
  background: "linear-gradient(180deg, #ffffff 0%, #fff5eb 100%)",
  border: "1px solid rgba(23, 23, 23, 0.08)",
  color: "#6b4d2f",
  fontSize: 12,
  fontWeight: 800,
} as const;

function nameStyle(isAi: boolean) {
  return {
    color: isAi ? "#a76822" : "#8b7c6a",
    fontSize: 12,
    fontWeight: 700,
    letterSpacing: isAi ? "0.01em" : "normal",
  } as const;
}

function bubbleStyle(isAi: boolean) {
  return {
    maxWidth: "88%",
    padding: "13px 15px",
    borderRadius: isAi ? "24px 24px 24px 10px" : "24px 24px 10px 24px",
    background: isAi
      ? "linear-gradient(180deg, rgba(255,255,255,0.98) 0%, rgba(255,248,240,0.92) 100%)"
      : "linear-gradient(180deg, rgba(255,255,255,0.96) 0%, rgba(255,243,231,0.9) 100%)",
    color: isAi ? "#171717" : "#2c241d",
    border: isAi
      ? "1px solid rgba(255, 106, 42, 0.08)"
      : "1px solid rgba(255, 122, 26, 0.14)",
    fontSize: 14,
    lineHeight: 1.68,
    whiteSpace: "pre-wrap",
    boxShadow: isAi
      ? "0 20px 34px rgba(34, 24, 11, 0.06)"
      : "0 16px 30px rgba(120, 76, 36, 0.08)",
  } as const;
}

const thinkingBubbleStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 8,
  color: "#7b7267",
  padding: "11px 14px",
  minHeight: 40,
} as const;

const dotsStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 3,
} as const;

const dotStyle = {
  width: 4,
  height: 4,
  borderRadius: "50%",
  background: "rgba(255, 122, 26, 0.72)",
  animation: "thinking-dot 900ms ease-in-out infinite",
} as const;
