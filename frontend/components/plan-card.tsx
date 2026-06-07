import type { ReactNode } from "react";
import type { PlanCard as PlanCardType } from "../lib/types";
import {
  formatAudience,
  formatBudgetBand,
  formatDistance,
  planDisplayTitle,
  renderSparkleIcon,
  sanitizeVisibleText,
  stopKindIcon,
  stopKindLabel,
  stopMetaItems,
} from "../lib/display";

type PlanCardProps = {
  badge: string;
  plan: PlanCardType;
  action?: ReactNode;
};

export function PlanCard({ badge, plan, action }: PlanCardProps) {
  const reasons = [...plan.origin_notes, ...plan.reasons].filter(Boolean).slice(0, 5);

  return (
    <article style={cardStyle}>
      <div style={headerStyle}>
        <div style={badgeStyle}>{badge}</div>
        {action ? <div style={actionSlotStyle}>{action}</div> : null}
      </div>

      <div style={titleStyle}>{planDisplayTitle(plan)}</div>

      <div style={metricGridStyle}>
        <Metric label="适合人群" value={formatAudience(plan.target_group)} />
        <Metric label="人均预算" value={formatBudgetBand(plan.budget_band)} />
        <Metric label="预计花销" value={`¥${plan.estimated_total_cost}`} />
        <Metric label="距离参考" value={formatDistance(plan.total_distance_km, plan.distance_scope)} />
      </div>

      <section style={sectionStyle}>
        <SectionLabel icon="→" label="路线判断" />
        <div style={routeFitStyle}>{sanitizeVisibleText(plan.route_fit_label)}</div>
      </section>

      <section style={sectionStyle}>
        <SectionLabel icon="◎" label="这套安排包含" />
        <div style={timelineStyle}>
          {plan.stops.map((stop, index) => (
            <div key={`${plan.plan_id}-${stop.kind}-${stop.name}`} style={stopRowStyle}>
              <div style={stopTimelineStyle}>
                <div style={stopIconStyle}>{stopKindIcon(stop.kind)}</div>
                {index < plan.stops.length - 1 ? <div style={stopConnectorStyle} /> : null}
              </div>

              <div style={stopStyle}>
                <div style={stopHeaderStyle}>
                  <strong style={stopNameStyle}>{sanitizeVisibleText(stop.name)}</strong>
                  <span style={stopKindTagStyle}>{stopKindLabel(stop.kind)}</span>
                </div>
                <div style={stopMetaRowStyle}>
                  {stopMetaItems(stop).map((item) => (
                    <span key={`${stop.name}-${item}`} style={stopMetaChipStyle}>
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section style={sectionStyle}>
        <SectionLabel icon="✦" label="为什么这么排" />
        <div style={reasonListStyle}>
          {reasons.map((reason) => (
            <div key={`${plan.plan_id}-${reason}`} style={reasonItemStyle}>
              <span style={reasonIconStyle}>{renderSparkleIcon()}</span>
              <span>{sanitizeVisibleText(reason)}</span>
            </div>
          ))}
        </div>
      </section>
    </article>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div style={metricStyle}>
      <div style={metricLabelStyle}>{label}</div>
      <div style={metricValueStyle}>{value}</div>
    </div>
  );
}

function SectionLabel({ icon, label }: { icon: string; label: string }) {
  return (
    <div style={sectionLabelStyle}>
      <span style={sectionIconStyle}>{icon}</span>
      <strong>{label}</strong>
    </div>
  );
}

const cardStyle = {
  display: "grid",
  gap: 15,
  padding: 18,
  borderRadius: 22,
  border: "1px solid rgba(23, 23, 23, 0.06)",
  background: "rgba(255,255,255,0.96)",
  boxShadow: "0 16px 30px rgba(28, 20, 12, 0.04)",
} as const;

const headerStyle = {
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: 10,
} as const;

const badgeStyle = {
  display: "inline-flex",
  alignItems: "center",
  justifySelf: "start",
  padding: "5px 9px",
  borderRadius: 999,
  background: "#fff4ec",
  color: "#ff6a2a",
  fontSize: 11,
  fontWeight: 700,
} as const;

const actionSlotStyle = {
  flexShrink: 0,
} as const;

const titleStyle = {
  color: "#171717",
  fontSize: 16,
  fontWeight: 820,
  lineHeight: 1.35,
} as const;

const metricGridStyle = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: 9,
} as const;

const metricStyle = {
  borderRadius: 15,
  padding: "12px 13px",
  background: "rgba(247, 247, 249, 0.88)",
  border: "1px solid rgba(23, 23, 23, 0.04)",
} as const;

const metricLabelStyle = {
  color: "#8d8a86",
  fontSize: 11,
  lineHeight: 1.2,
} as const;

const metricValueStyle = {
  marginTop: 6,
  color: "#171717",
  fontSize: 13,
  lineHeight: 1.22,
  fontWeight: 700,
} as const;

const sectionStyle = {
  display: "grid",
  gap: 9,
} as const;

const sectionLabelStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 7,
  color: "#2f2a23",
  fontSize: 13,
  fontWeight: 700,
} as const;

const sectionIconStyle = {
  width: 19,
  height: 19,
  borderRadius: "50%",
  display: "grid",
  placeItems: "center",
  background: "rgba(255, 244, 236, 0.88)",
  color: "#ff6a2a",
  fontSize: 10,
  fontWeight: 700,
} as const;

const routeFitStyle = {
  borderRadius: 15,
  padding: "11px 12px",
  background: "rgba(247, 247, 249, 0.88)",
  color: "#4d453d",
  fontSize: 12,
  lineHeight: 1.55,
} as const;

const timelineStyle = {
  display: "grid",
  gap: 0,
} as const;

const stopRowStyle = {
  display: "grid",
  gridTemplateColumns: "24px minmax(0, 1fr)",
  gap: 10,
  alignItems: "stretch",
} as const;

const stopTimelineStyle = {
  display: "grid",
  gridTemplateRows: "22px minmax(0, 1fr)",
  justifyItems: "center",
  gap: 5,
} as const;

const stopIconStyle = {
  width: 22,
  height: 22,
  borderRadius: "50%",
  display: "grid",
  placeItems: "center",
  background: "#fff4ec",
  color: "#ff6a2a",
  border: "1px solid rgba(255, 106, 42, 0.12)",
} as const;

const stopConnectorStyle = {
  width: 1,
  minHeight: 18,
  background: "rgba(255, 176, 128, 0.3)",
} as const;

const stopStyle = {
  marginBottom: 9,
  borderRadius: 16,
  padding: "12px 13px",
  background: "rgba(247, 247, 249, 0.88)",
  border: "1px solid rgba(23, 23, 23, 0.04)",
} as const;

const stopHeaderStyle = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  gap: 10,
  alignItems: "start",
} as const;

const stopNameStyle = {
  color: "#1d1a17",
  fontSize: 13,
  lineHeight: 1.36,
  fontWeight: 700,
} as const;

const stopKindTagStyle = {
  borderRadius: 999,
  padding: "4px 7px",
  background: "rgba(255,255,255,0.72)",
  color: "#8d8a86",
  fontSize: 10,
  fontWeight: 600,
  whiteSpace: "nowrap",
} as const;

const stopMetaRowStyle = {
  display: "flex",
  flexWrap: "wrap",
  gap: 6,
  marginTop: 9,
} as const;

const stopMetaChipStyle = {
  display: "inline-flex",
  alignItems: "center",
  borderRadius: 999,
  padding: "5px 8px",
  background: "rgba(255,255,255,0.72)",
  color: "#726961",
  fontSize: 10,
  lineHeight: 1.2,
} as const;

const reasonListStyle = {
  display: "grid",
  gap: 8,
} as const;

const reasonItemStyle = {
  display: "grid",
  gridTemplateColumns: "18px minmax(0, 1fr)",
  gap: 8,
  alignItems: "start",
  color: "#4d453d",
  fontSize: 12,
  lineHeight: 1.65,
} as const;

const reasonIconStyle = {
  width: 18,
  height: 18,
  color: "rgba(255, 106, 42, 0.58)",
  display: "grid",
  placeItems: "center",
} as const;
