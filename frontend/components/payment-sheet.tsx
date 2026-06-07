import { BottomSheet } from "./bottom-sheet";
import { sanitizeVisibleText } from "../lib/display";
import type {
  ConversationMember,
  PaymentMode,
  PaymentSplitState,
} from "../lib/types";

type InviteCandidate = {
  user_id: string;
  display_name: string;
};

type PaymentSheetProps = {
  open: boolean;
  mode: PaymentMode;
  amount: number;
  selectedPayers: string[];
  members: ConversationMember[];
  ownerUserId: string;
  activePayment: PaymentSplitState | null;
  inviteCandidates: InviteCandidate[];
  submitting: boolean;
  isOwnerActor: boolean;
  onClose: () => void;
  onModeChange: (mode: PaymentMode) => void;
  onAmountChange: (amount: number) => void;
  onTogglePayer: (userId: string) => void;
  onInviteMember: (userId: string) => void;
  onSubmit: () => void;
};

export function PaymentSheet({
  open,
  mode,
  amount,
  selectedPayers,
  members,
  ownerUserId,
  activePayment,
  inviteCandidates,
  submitting,
  isOwnerActor,
  onClose,
  onModeChange,
  onAmountChange,
  onTogglePayer,
  onInviteMember,
  onSubmit,
}: PaymentSheetProps) {
  const splitSelectionTooSmall = mode === "split_bill" && selectedPayers.length < 2;
  const submitDisabled = submitting || !isOwnerActor || splitSelectionTooSmall;
  const payerCount = mode === "owner_pays" ? 1 : selectedPayers.length;
  const splitAmount =
    mode === "split_bill" && payerCount > 0
      ? Math.round((amount / payerCount) * 100) / 100
      : amount;

  return (
    <BottomSheet
      open={open}
      title="确认付款方式"
      subtitle="先确定谁来付，再继续执行当前方案。"
      onClose={onClose}
      footer={
        <button
          type="button"
          disabled={submitDisabled}
          onClick={onSubmit}
          style={submitButtonStyle(submitDisabled)}
        >
          {isOwnerActor ? "生成付款方案并继续执行" : "仅发起人可设置付款"}
        </button>
      }
    >
      <div style={{ display: "grid", gap: 20 }}>
        <div style={summaryPanelStyle}>
          <div>
            <div style={summaryEyebrowStyle}>当前付款安排</div>
            <div style={summaryAmountStyle}>¥{amount}</div>
          </div>
          <div style={summaryMetaPanelStyle}>
            <div style={summaryMetaItemStyle}>
              <span style={summaryMetaLabelStyle}>方式</span>
              <strong>{mode === "owner_pays" ? "我自己付" : "AA 分摊"}</strong>
            </div>
            <div style={summaryMetaItemStyle}>
              <span style={summaryMetaLabelStyle}>参与人数</span>
              <strong>{payerCount} 人</strong>
            </div>
          </div>
        </div>

        <div style={modeGridStyle}>
          <button
            type="button"
            onClick={() => onModeChange("owner_pays")}
            style={modeCardStyle(mode === "owner_pays")}
          >
            <strong>我自己付</strong>
            <span style={modeDescStyle}>由发起人统一完成付款，流程最短。</span>
            <span style={modeTagStyle}>适合先快速定下来</span>
          </button>

          <button
            type="button"
            onClick={() => onModeChange("split_bill")}
            style={modeCardStyle(mode === "split_bill")}
          >
            <strong>AA 分摊</strong>
            <span style={modeDescStyle}>
              选择参与分摊的群成员；如果现在只有你自己，可以先邀请朋友加入。
            </span>
            <span style={modeTagStyle}>+ 邀请一起 AA</span>
          </button>
        </div>

        <label style={{ display: "grid", gap: 8 }}>
          <span style={labelStyle}>总金额</span>
          <input
            type="number"
            min={1}
            value={amount}
            onChange={(event) => onAmountChange(Number(event.target.value))}
            style={inputStyle}
          />
        </label>

        {mode === "split_bill" && payerCount > 0 ? (
          <div style={splitPreviewStyle}>
            <strong>当前预估</strong>
            <div style={{ marginTop: 6, lineHeight: 1.7 }}>
              现在选中 {payerCount} 人，平均每人约 ¥{splitAmount}。
            </div>
          </div>
        ) : null}

        {mode === "split_bill" ? (
          <div style={invitePanelStyle}>
            <div style={inviteHeaderStyle}>
              <strong>+ 邀请一起 AA</strong>
              <span style={inviteHintStyle}>拉朋友进群后会自动加入当前分摊选择。</span>
            </div>
            {inviteCandidates.length > 0 ? (
              <div style={inviteCandidateGridStyle}>
                {inviteCandidates.map((candidate) => (
                  <button
                    key={candidate.user_id}
                    type="button"
                    disabled={submitting}
                    onClick={() => onInviteMember(candidate.user_id)}
                    style={inviteCandidateButtonStyle}
                  >
                    + {candidate.display_name}
                  </button>
                ))}
              </div>
            ) : (
              <div style={inviteEmptyStyle}>当前没有可邀请的新成员，可以直接勾选已有成员。</div>
            )}
          </div>
        ) : null}

        <div style={{ display: "grid", gap: 10 }}>
          <div style={memberSectionHeaderStyle}>
            <div style={labelStyle}>
              {mode === "owner_pays" ? "付款人" : "参与分摊的成员"}
            </div>
            {mode === "split_bill" ? (
              <span style={memberSectionHintStyle}>至少选择 2 人</span>
            ) : null}
          </div>

          {members.map((member) => {
            const checked =
              mode === "owner_pays"
                ? member.user_id === ownerUserId
                : selectedPayers.includes(member.user_id);

            return (
              <label key={member.user_id} style={payerRowStyle(checked)}>
                <span style={checkBadgeStyle(checked)}>{checked ? "✓" : ""}</span>
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={mode === "owner_pays"}
                  onChange={() => onTogglePayer(member.user_id)}
                  style={hiddenCheckboxStyle}
                />
                <span style={{ fontWeight: 700, color: "#171717" }}>
                  {member.display_name}
                  {member.user_id === ownerUserId ? "（发起人）" : ""}
                </span>
              </label>
            );
          })}
        </div>

        {mode === "split_bill" && splitSelectionTooSmall ? (
          <div style={warningBoxStyle}>AA 至少需要两位成员参与，先邀请伙伴一起 AA。</div>
        ) : null}

        <div style={tipBoxStyle}>
          这笔群内付款会保留 7 天，过期后自动失效，避免一直挂在群里。
        </div>

        {activePayment ? (
          <div style={currentPaymentStyle}>
            <strong>
              当前付款：{activePayment.mode === "owner_pays" ? "我自己付" : "AA 分摊"}
            </strong>
            <div style={{ marginTop: 6, lineHeight: 1.7 }}>
              状态：{sanitizeVisibleText(activePayment.status)} · 自动失效时间{" "}
              {formatShortDate(activePayment.payment_expires_at)}
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 10 }}>
              {activePayment.participants.map((participant) => (
                <span key={participant.user_id} style={participantTagStyle}>
                  {participant.display_name} · ¥{participant.amount}
                </span>
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </BottomSheet>
  );
}

function formatShortDate(value: string) {
  return value.replace("T", " ").slice(0, 16);
}

const modeGridStyle = {
  display: "grid",
  gap: 12,
} as const;

const summaryPanelStyle = {
  display: "grid",
  gap: 16,
  padding: "18px 18px 16px",
  borderRadius: 24,
  background: "linear-gradient(180deg, #fffaf4 0%, #fff2e7 100%)",
  border: "1px solid rgba(255, 166, 107, 0.16)",
  boxShadow: "0 18px 28px rgba(34, 24, 11, 0.05)",
} as const;

const summaryEyebrowStyle = {
  color: "#b07b46",
  fontSize: 12,
  fontWeight: 800,
  letterSpacing: "0.06em",
} as const;

const summaryAmountStyle = {
  marginTop: 8,
  color: "#171717",
  fontSize: 34,
  fontWeight: 900,
  letterSpacing: "0",
} as const;

const summaryMetaPanelStyle = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: 10,
} as const;

const summaryMetaItemStyle = {
  display: "grid",
  gap: 6,
  padding: "12px 14px",
  borderRadius: 16,
  background: "rgba(255,255,255,0.72)",
} as const;

const summaryMetaLabelStyle = {
  color: "#a48a72",
  fontSize: 12,
} as const;

function modeCardStyle(active: boolean) {
  return {
    display: "grid",
    gap: 8,
    border: `1px solid ${active ? "rgba(255, 106, 42, 0.18)" : "rgba(23, 23, 23, 0.08)"}`,
    borderRadius: 22,
    padding: "16px 18px",
    background: active ? "#fff7ef" : "#ffffff",
    color: "#171717",
    textAlign: "left",
    cursor: "pointer",
    boxShadow: active
      ? "0 14px 24px rgba(255, 106, 42, 0.08)"
      : "0 8px 16px rgba(34, 24, 11, 0.03)",
  } as const;
}

const modeDescStyle = {
  color: "#8b7c6a",
  lineHeight: 1.7,
} as const;

const modeTagStyle = {
  justifySelf: "start",
  borderRadius: 999,
  padding: "7px 10px",
  background: "rgba(255,255,255,0.78)",
  color: "#b07b46",
  fontSize: 12,
  fontWeight: 700,
} as const;

const labelStyle = {
  color: "#171717",
  fontWeight: 800,
} as const;

const inputStyle = {
  width: "100%",
  padding: "13px 14px",
  borderRadius: 16,
  border: "1px solid rgba(23, 23, 23, 0.08)",
  background: "#ffffff",
} as const;

const invitePanelStyle = {
  display: "grid",
  gap: 12,
  padding: "14px 16px",
  borderRadius: 20,
  background: "#fff8f2",
  border: "1px solid rgba(255, 166, 107, 0.18)",
} as const;

const inviteHeaderStyle = {
  display: "grid",
  gap: 4,
  color: "#8d5d22",
} as const;

const inviteHintStyle = {
  color: "#a37c52",
  fontSize: 12,
  lineHeight: 1.6,
} as const;

const inviteCandidateGridStyle = {
  display: "flex",
  flexWrap: "wrap",
  gap: 8,
} as const;

const inviteCandidateButtonStyle = {
  border: "1px solid rgba(255, 166, 107, 0.22)",
  borderRadius: 999,
  padding: "8px 12px",
  background: "#ffffff",
  color: "#8d5d22",
  fontWeight: 700,
  cursor: "pointer",
} as const;

const inviteEmptyStyle = {
  color: "#8b7c6a",
  fontSize: 12,
  lineHeight: 1.6,
} as const;

const memberSectionHeaderStyle = {
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: 12,
} as const;

const memberSectionHintStyle = {
  color: "#a37c52",
  fontSize: 12,
  fontWeight: 700,
} as const;

function payerRowStyle(checked: boolean) {
  return {
    position: "relative",
    display: "flex",
    alignItems: "center",
    gap: 10,
    padding: "13px 14px",
    borderRadius: 16,
    background: checked ? "#fff8f2" : "#fffdfb",
    border: `1px solid ${
      checked ? "rgba(255, 106, 42, 0.14)" : "rgba(23, 23, 23, 0.06)"
    }`,
  } as const;
}

function checkBadgeStyle(checked: boolean) {
  return {
    width: 18,
    height: 18,
    borderRadius: "50%",
    display: "grid",
    placeItems: "center",
    background: checked ? "#ff6a2a" : "#ffffff",
    border: `1px solid ${
      checked ? "rgba(255, 106, 42, 0.18)" : "rgba(23, 23, 23, 0.14)"
    }`,
    color: "#ffffff",
    fontSize: 11,
    fontWeight: 800,
    flexShrink: 0,
  } as const;
}

const hiddenCheckboxStyle = {
  position: "absolute",
  opacity: 0,
  pointerEvents: "none",
} as const;

const splitPreviewStyle = {
  padding: "14px 16px",
  borderRadius: 20,
  background: "#fffdf7",
  border: "1px solid rgba(255, 197, 112, 0.22)",
  color: "#8b5b18",
  lineHeight: 1.7,
} as const;

const warningBoxStyle = {
  padding: "12px 14px",
  borderRadius: 16,
  background: "#fff3f0",
  border: "1px solid rgba(255, 106, 42, 0.16)",
  color: "#b14e1f",
  lineHeight: 1.6,
  fontSize: 12,
} as const;

const tipBoxStyle = {
  padding: "15px 16px",
  borderRadius: 20,
  background: "#fff7ef",
  border: "1px solid rgba(255, 148, 84, 0.18)",
  color: "#9a5b18",
  lineHeight: 1.7,
} as const;

const currentPaymentStyle = {
  padding: "15px 16px",
  borderRadius: 20,
  background: "#effbf3",
  border: "1px solid rgba(43, 167, 91, 0.14)",
  color: "#1f7a45",
} as const;

const participantTagStyle = {
  display: "inline-flex",
  alignItems: "center",
  padding: "6px 10px",
  borderRadius: 999,
  background: "#ffffff",
  color: "#1f7a45",
  fontSize: 12,
  fontWeight: 700,
} as const;

function submitButtonStyle(disabled: boolean) {
  return {
    border: "none",
    borderRadius: 18,
    padding: "14px 16px",
    background: disabled ? "#d7dce4" : "#ff6a2a",
    color: "#ffffff",
    cursor: disabled ? "not-allowed" : "pointer",
    fontWeight: 700,
    boxShadow: disabled ? "none" : "0 14px 28px rgba(255, 106, 42, 0.18)",
  } as const;
}
