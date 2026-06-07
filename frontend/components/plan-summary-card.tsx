import type { NextUIAction, PlanCard as PlanCardType } from "../lib/types";
import {
  formatAudience,
  formatDistance,
  formatPlanVersion,
  planDisplayTitle,
  sanitizeVisibleText,
  stopKindIcon,
} from "../lib/display";

type PlanSummaryCardProps = {
  plan: PlanCardType;
  planVersion: string;
  nextAction: NextUIAction;
  assumptions: string[];
  confirmDisabled: boolean;
  onOpenDetails: () => void;
  onConfirmPlan: () => void;
};

export function PlanSummaryCard({
  plan,
  planVersion,
  nextAction,
  assumptions,
  confirmDisabled,
  onOpenDetails,
  onConfirmPlan,
}: PlanSummaryCardProps) {
  const stopPreview = plan.stops.slice(0, 3);

  return (
    <article style={cardStyle}>
      <div style={heroStyle}>
        <div style={tagRowStyle}>
          <span style={versionTagStyle}>{formatPlanVersion(planVersion)}</span>
          <span style={statusTagStyle}>{labelForAction(nextAction)}</span>
        </div>

        <div style={headlineWrapStyle}>
          <div style={eyebrowStyle}>小团推荐</div>
          <div style={titleTextStyle}>{planDisplayTitle(plan)}</div>
          <div style={titleTagsStyle}>
            {stopPreview.map((stop) => (
              <span key={`${plan.plan_id}-${stop.kind}-${stop.name}`} style={titleTagStyle}>
                <span style={titleIconStyle}>{stopKindIcon(stop.kind)}</span>
                <span>{sanitizeVisibleText(stop.name)}</span>
              </span>
            ))}
          </div>
        </div>
      </div>

      <div style={metricGridStyle}>
        <Metric label="预计花销" value={`¥${plan.estimated_total_cost}`} />
        <Metric label="距离参考" value={formatDistance(plan.total_distance_km, plan.distance_scope)} />
        <Metric label="适合人群" value={formatAudience(plan.target_group)} />
      </div>

      {assumptions.length > 0 ? (
        <div style={assumptionHintStyle}>已按默认偏好补齐部分信息</div>
      ) : null}

      <div style={actionRowStyle}>
        <button
          type="button"
          disabled={confirmDisabled}
          onClick={onConfirmPlan}
          style={confirmButtonStyle(confirmDisabled)}
        >
          确认方案
        </button>
        <button type="button" onClick={onOpenDetails} style={detailButtonStyle}>
          查看完整方案
        </button>
      </div>
    </article>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div style={metricCardStyle}>
      <div style={metricLabelStyle}>{label}</div>
      <div style={metricValueStyle}>{value}</div>
    </div>
  );
}

function labelForAction(action: NextUIAction) {
  switch (action) {
    case "confirm_plan":
      return "等待确认";
    case "partial_confirm":
      return "支持局部调整";
    case "choose_fallback":
      return "可切换备选";
    case "hold_expiring":
      return "资源快过期";
    case "task_paused":
      return "任务暂停";
    default:
      return "已生成结果";
  }
}

const heroStyle = {
  display: "grid",
  gap: 12,
} as const;

const cardStyle = {
  display: "grid",
  gap: 15,
  padding: 17,
  borderRadius: 22,
  background: "rgba(255,255,255,0.96)",
  border: "1px solid rgba(23, 23, 23, 0.06)",
  boxShadow: "0 18px 34px rgba(35, 31, 27, 0.06)",
} as const;

const tagRowStyle = {
  display: "flex",
  gap: 7,
  flexWrap: "wrap",
} as const;

const headlineWrapStyle = {
  display: "grid",
  gap: 8,
} as const;

const eyebrowStyle = {
  color: "#ff6a2a",
  fontSize: 11,
  fontWeight: 700,
  letterSpacing: 0,
} as const;

const titleTextStyle = {
  color: "#171717",
  fontSize: 15,
  fontWeight: 800,
  lineHeight: 1.35,
} as const;

const titleTagsStyle = {
  display: "flex",
  flexWrap: "wrap",
  gap: 7,
} as const;

const titleTagStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 6,
  maxWidth: "100%",
  borderRadius: 999,
  padding: "7px 10px 7px 8px",
  background: "rgba(247, 247, 249, 0.94)",
  border: "1px solid rgba(23, 23, 23, 0.05)",
  color: "#191511",
  fontSize: 13,
  fontWeight: 700,
  lineHeight: 1.25,
} as const;

const titleIconStyle = {
  width: 18,
  height: 18,
  borderRadius: "50%",
  display: "grid",
  placeItems: "center",
  background: "#fff2ea",
  color: "#ff6a2a",
  flexShrink: 0,
} as const;

const versionTagStyle = {
  display: "inline-flex",
  alignItems: "center",
  padding: "5px 9px",
  borderRadius: 999,
  background: "#fff4ec",
  color: "#ff6a2a",
  fontSize: 10,
  fontWeight: 700,
} as const;

const statusTagStyle = {
  display: "inline-flex",
  alignItems: "center",
  padding: "5px 9px",
  borderRadius: 999,
  background: "#edf5ff",
  color: "#2766d7",
  fontSize: 10,
  fontWeight: 700,
} as const;

const metricGridStyle = {
  display: "grid",
  gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
  gap: 8,
} as const;

const metricCardStyle = {
  borderRadius: 15,
  padding: "10px 9px",
  background: "rgba(247, 247, 249, 0.82)",
  border: "1px solid rgba(23, 23, 23, 0.04)",
} as const;

const metricLabelStyle = {
  color: "#8d8a86",
  fontSize: 10,
  lineHeight: 1.2,
} as const;

const metricValueStyle = {
  marginTop: 5,
  fontWeight: 700,
  color: "#171717",
  fontSize: 12,
  lineHeight: 1.25,
} as const;

const assumptionHintStyle = {
  color: "#8d8a86",
  fontSize: 11,
  lineHeight: 1.4,
} as const;

const actionRowStyle = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)",
  gap: 9,
} as const;

function confirmButtonStyle(disabled: boolean) {
  return {
    border: "none",
    borderRadius: 999,
    padding: "11px 12px",
    background: disabled ? "#d7dce4" : "linear-gradient(180deg, #ff844f 0%, #ff6a2a 100%)",
    color: "#ffffff",
    cursor: disabled ? "not-allowed" : "pointer",
    fontSize: 13,
    fontWeight: 700,
    textAlign: "center",
    boxShadow: disabled ? "none" : "0 12px 22px rgba(255, 106, 42, 0.15)",
  } as const;
}

const detailButtonStyle = {
  border: "1px solid rgba(23, 23, 23, 0.06)",
  borderRadius: 999,
  padding: "11px 12px",
  background: "rgba(255,255,255,0.78)",
  color: "#2f2a23",
  cursor: "pointer",
  fontSize: 13,
  fontWeight: 650,
  textAlign: "center",
} as const;
