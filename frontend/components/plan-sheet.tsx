import { BottomSheet } from "./bottom-sheet";
import { PlanCard } from "./plan-card";
import { formatPlanVersion, sanitizeVisibleText } from "../lib/display";
import type {
  NextUIAction,
  PlanCard as PlanCardType,
  PlanExplanation,
  RecoveryPayload,
} from "../lib/types";

type PlanSheetProps = {
  open: boolean;
  mainPlan: PlanCardType | null;
  fallbackPlan: PlanCardType | null;
  explanation: PlanExplanation | null;
  assumptions: string[];
  recoveryInfo: RecoveryPayload | null;
  nextAction: NextUIAction;
  planVersion: string;
  isOwnerActor: boolean;
  submitting: boolean;
  onClose: () => void;
  onConfirmPlan: () => void;
  onPartialConfirm: () => void;
  onOpenPayment: () => void;
  onResumeTask: () => void;
  onAcceptFallback: (planId: string) => void;
};

export function PlanSheet({
  open,
  mainPlan,
  fallbackPlan,
  explanation: _explanation,
  assumptions,
  recoveryInfo,
  nextAction,
  planVersion,
  isOwnerActor,
  submitting,
  onClose,
  onConfirmPlan,
  onPartialConfirm,
  onOpenPayment,
  onResumeTask,
  onAcceptFallback,
}: PlanSheetProps) {
  const fallbackAction = fallbackPlan ? (
    <button
      type="button"
      disabled={submitting || !isOwnerActor}
      onClick={() => onAcceptFallback(fallbackPlan.plan_id)}
      style={chooseFallbackButtonStyle(submitting || !isOwnerActor)}
    >
      选择这版
    </button>
  ) : null;

  return (
    <BottomSheet
      open={open}
      title="这次安排的完整方案"
      subtitle={`当前${formatPlanVersion(planVersion)} · ${labelForAction(nextAction)}`}
      onClose={onClose}
      footer={
        <div style={footerActionsStyle}>
          <button
            type="button"
            disabled={submitting || !isOwnerActor}
            onClick={onConfirmPlan}
            style={primaryButtonStyle(submitting || !isOwnerActor)}
          >
            <span style={primaryActionContentStyle}>
              <span style={primaryActionTitleStyle}>确认方案</span>
              <span style={primaryActionHintStyle}>先选择付款方式，再继续执行</span>
            </span>
          </button>

          <div style={secondaryActionGridStyle}>
            <button
              type="button"
              disabled={submitting}
              onClick={onPartialConfirm}
              style={secondaryButtonStyle}
            >
              <span style={secondaryButtonTitleStyle}>保留餐厅，换活动</span>
              <span style={secondaryButtonHintStyle}>只重排一部分</span>
            </button>

            <button
              type="button"
              disabled={!mainPlan}
              onClick={onOpenPayment}
              style={secondaryButtonStyle}
            >
              <span style={secondaryButtonTitleStyle}>付款方式</span>
              <span style={secondaryButtonHintStyle}>查看或调整分摊</span>
            </button>

            {(nextAction === "hold_expiring" || nextAction === "task_paused") && (
              <button
                type="button"
                disabled={submitting}
                onClick={onResumeTask}
                style={secondaryButtonStyle}
              >
                <span style={secondaryButtonTitleStyle}>继续当前任务</span>
                <span style={secondaryButtonHintStyle}>沿用当前上下文</span>
              </button>
            )}
          </div>
        </div>
      }
    >
      {mainPlan ? (
        <div style={{ display: "grid", gap: 16 }}>
          {!isOwnerActor ? (
            <div style={ownerNoticeStyle}>
              当前不是发起人。你可以继续补充条件或局部调整，但确认执行仍由发起人操作。
            </div>
          ) : null}

          {assumptions.length > 0 ? (
            <div style={assumptionBoxStyle}>
              <strong>这一版沿用了部分默认假设</strong>
              <div style={assumptionListStyle}>
                {assumptions.map((item) => (
                  <span key={item} style={assumptionPillStyle}>
                    {formatAssumption(item)}
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          <PlanCard badge="主方案" plan={mainPlan} />

          {fallbackPlan ? (
            <PlanCard badge="备选方案" plan={fallbackPlan} action={fallbackAction} />
          ) : null}

          {recoveryInfo ? (
            <div style={recoveryStyle}>
              <strong>恢复提示</strong>
              <div style={{ marginTop: 6, lineHeight: 1.7 }}>
                {sanitizeVisibleText(recoveryInfo.message)}
              </div>
            </div>
          ) : null}
        </div>
      ) : (
        <p style={{ margin: 0, color: "#6d6d6d", lineHeight: 1.7 }}>
          当前还没有可展示的完整方案。
        </p>
      )}
    </BottomSheet>
  );
}

function labelForAction(action: NextUIAction) {
  switch (action) {
    case "answer_clarification":
      return "等待补充";
    case "confirm_plan":
      return "等待确认";
    case "partial_confirm":
      return "可局部调整";
    case "manual_confirm":
      return "需要人工确认";
    case "hold_expiring":
      return "资源即将过期";
    case "choose_fallback":
      return "建议切换备选";
    case "task_paused":
      return "任务已暂停";
    case "resume_task":
      return "等待恢复";
    default:
      return "已生成结果";
  }
}

function formatAssumption(item: string) {
  const labels: Record<string, string> = {
    "audience=friends": "默认朋友聚会",
    "audience=family": "默认家人亲子",
    "audience=couple": "默认情侣约会",
    "start_time_preference=evening": "默认傍晚出发",
    "budget_band=mid": "默认人均 100-200 元",
    "budget_band=low": "默认人均 50-100 元",
    "budget_band=mid_high": "默认人均 200 元以上 / 不限",
    "indoor_preference=no_preference": "默认室内室外都可",
    "indoor_preference=indoor": "默认室内优先",
    "indoor_preference=outdoor": "默认户外优先",
  };
  return labels[item] ?? sanitizeVisibleText(item);
}

const footerActionsStyle = {
  display: "grid",
  gap: 12,
} as const;

const primaryActionContentStyle = {
  display: "grid",
  gap: 4,
  textAlign: "left",
} as const;

const primaryActionTitleStyle = {
  fontSize: 16,
  fontWeight: 800,
} as const;

const primaryActionHintStyle = {
  fontSize: 12,
  opacity: 0.88,
} as const;

const secondaryActionGridStyle = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: 10,
} as const;

const ownerNoticeStyle = {
  padding: "14px 16px",
  borderRadius: 18,
  background: "#fff8f2",
  border: "1px solid rgba(255, 166, 107, 0.18)",
  color: "#8f5d24",
  lineHeight: 1.7,
} as const;

const assumptionBoxStyle = {
  display: "grid",
  gap: 10,
  padding: "14px 16px",
  borderRadius: 20,
  background: "#fffdf9",
  border: "1px solid rgba(23, 23, 23, 0.06)",
} as const;

const assumptionListStyle = {
  display: "flex",
  flexWrap: "wrap",
  gap: 8,
} as const;

const assumptionPillStyle = {
  display: "inline-flex",
  alignItems: "center",
  borderRadius: 999,
  padding: "7px 10px",
  background: "#fff4ec",
  color: "#9a641e",
  fontSize: 12,
  fontWeight: 700,
} as const;

const recoveryStyle = {
  display: "grid",
  gap: 6,
  padding: "15px 16px",
  borderRadius: 20,
  background: "#fff8f2",
  border: "1px solid rgba(255, 148, 84, 0.18)",
  color: "#8f5d24",
} as const;

function primaryButtonStyle(disabled: boolean) {
  return {
    border: "none",
    borderRadius: 18,
    padding: "15px 16px",
    background: disabled ? "#d7dce4" : "#ff6a2a",
    color: "#ffffff",
    cursor: disabled ? "not-allowed" : "pointer",
    boxShadow: disabled ? "none" : "0 14px 28px rgba(255, 106, 42, 0.18)",
  } as const;
}

const secondaryButtonStyle = {
  border: "1px solid rgba(23, 23, 23, 0.08)",
  borderRadius: 18,
  padding: "12px 13px",
  background: "#ffffff",
  display: "grid",
  gap: 4,
  textAlign: "left",
} as const;

const secondaryButtonTitleStyle = {
  color: "#171717",
  fontSize: 13,
  fontWeight: 800,
} as const;

const secondaryButtonHintStyle = {
  color: "#8b7c6a",
  fontSize: 11,
  lineHeight: 1.5,
} as const;

function chooseFallbackButtonStyle(disabled: boolean) {
  return {
    border: "1px solid rgba(255, 106, 42, 0.18)",
    borderRadius: 999,
    padding: "8px 11px",
    background: disabled ? "#f0f2f5" : "#fff7ef",
    color: disabled ? "#9aa2ad" : "#ff6a2a",
    cursor: disabled ? "not-allowed" : "pointer",
    fontWeight: 800,
    fontSize: 12,
  } as const;
}
