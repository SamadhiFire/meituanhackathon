import type { FormEvent } from "react";

type ComposerBarProps = {
  text: string;
  submitting: boolean;
  awaitingQuestion: boolean;
  directAiChat: boolean;
  actorName: string;
  assistantMention: string;
  onChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onOpenInvite: () => void;
};

export function ComposerBar({
  text,
  submitting,
  awaitingQuestion,
  directAiChat,
  actorName,
  assistantMention,
  onChange,
  onSubmit,
  onOpenInvite,
}: ComposerBarProps) {
  const submitDisabled = submitting || !text.trim();

  return (
    <form onSubmit={onSubmit} style={formStyle}>
      <div style={helperStyle}>
        {awaitingQuestion
          ? "补一句关键信息，小团就能继续安排。"
          : directAiChat
            ? `以 ${actorName} 发言，尽量带上人数、时间、预算、口味和出发地。`
            : `以 ${actorName} 发言，多人群里输入 ${assistantMention} 才会触发小团。`}
      </div>

      <div style={composerStyle}>
        <button
          type="button"
          onClick={onOpenInvite}
          style={plusButtonStyle}
          aria-label="邀请成员"
        >
          +
        </button>

        <div style={inputShellStyle}>
          <textarea
            rows={2}
            value={text}
            onChange={(event) => onChange(event.target.value)}
            placeholder={
              awaitingQuestion
                ? "回复偏好或出发地"
                : "例：我和3个朋友周六下午，从西湖文化广场出发，预算人均150，想吃饭+散步"
            }
            style={textareaStyle}
          />

          <button
            type="submit"
            disabled={submitDisabled}
            style={sendButtonStyle(submitDisabled)}
            aria-label="发送消息"
          >
            <span style={sendButtonInnerStyle}>
              <span>发送</span>
              <span style={sendArrowStyle}>↗</span>
            </span>
          </button>
        </div>
      </div>
    </form>
  );
}

const formStyle = {
  display: "grid",
  gap: 7,
} as const;

const helperStyle = {
  color: "#a29588",
  fontSize: 10,
  lineHeight: 1.35,
  paddingInline: 4,
} as const;

const composerStyle = {
  display: "grid",
  gridTemplateColumns: "42px minmax(0, 1fr)",
  gap: 8,
  alignItems: "end",
} as const;

const plusButtonStyle = {
  width: 42,
  height: 42,
  border: "1px solid rgba(255, 106, 42, 0.16)",
  borderRadius: "50%",
  background: "linear-gradient(180deg, #fff8ed 0%, #ffe8ca 100%)",
  color: "#ff6418",
  fontSize: 20,
  lineHeight: 1,
  cursor: "pointer",
  boxShadow: "0 10px 22px rgba(255, 106, 42, 0.11)",
} as const;

const inputShellStyle = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  gap: 8,
  alignItems: "center",
  padding: "6px 6px 6px 15px",
  borderRadius: 26,
  background: "linear-gradient(180deg, rgba(255,255,255,0.96) 0%, rgba(255,250,245,0.94) 100%)",
  border: "1px solid rgba(23, 23, 23, 0.06)",
  boxShadow:
    "0 14px 28px rgba(34, 24, 11, 0.07), inset 0 1px 0 rgba(255,255,255,0.72)",
} as const;

const textareaStyle = {
  width: "100%",
  minHeight: 32,
  padding: "6px 0",
  border: "none",
  background: "transparent",
  color: "#171717",
  fontSize: 13,
  lineHeight: 1.55,
  resize: "none",
} as const;

function sendButtonStyle(disabled: boolean) {
  return {
    border: "none",
    borderRadius: 999,
    padding: "10px 13px",
    background: disabled
      ? "linear-gradient(180deg, #d7dce4 0%, #cfd6e0 100%)"
      : "linear-gradient(180deg, #ff844f 0%, #ff6a2a 100%)",
    color: "#ffffff",
    cursor: disabled ? "not-allowed" : "pointer",
    fontSize: 12,
    fontWeight: 720,
    minWidth: 64,
    boxShadow: disabled ? "none" : "0 10px 20px rgba(255, 106, 42, 0.18)",
  } as const;
}

const sendButtonInnerStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 8,
} as const;

const sendArrowStyle = {
  fontSize: 13,
  lineHeight: 1,
} as const;
