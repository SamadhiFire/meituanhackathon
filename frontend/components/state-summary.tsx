import type { StateSummary as StateSummaryType } from "../lib/types";

type StateSummaryProps = {
  summary: StateSummaryType;
};

export function StateSummary({ summary }: StateSummaryProps) {
  return (
    <div style={gridStyle}>
      <StateItem label="Session ID" value={summary.session_id} />
      <StateItem label="当前 Task" value={summary.active_task_id} />
      <StateItem label="方案版本" value={summary.plan_version} />
      <StateItem
        label="Router 置信度"
        value={summary.router_confidence.toFixed(2)}
      />
      <StateItem label="重规划次数" value={String(summary.replan_count)} />
      <StateItem label="执行状态" value={summary.execution_status} />
      <StateItem label="过期时间" value={summary.expires_at ?? "暂无"} />
      <StateItem label="续期次数" value={String(summary.renew_count)} />
      <StateItem label="不确定次数" value={String(summary.uncertain_count)} />
      <StateItem label="暂停原因" value={summary.pause_reason ?? "暂无"} />
      <StateItem label="Chaos Mode" value={summary.chaos_mode ? "on" : "off"} />
    </div>
  );
}

function StateItem({ label, value }: { label: string; value: string }) {
  return (
    <div style={itemStyle}>
      <div style={{ color: "#667085", fontSize: 12, marginBottom: 6 }}>{label}</div>
      <div style={{ fontWeight: 700, wordBreak: "break-word" }}>{value}</div>
    </div>
  );
}

const gridStyle = {
  display: "grid",
  gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
  gap: 12,
} as const;

const itemStyle = {
  borderRadius: 16,
  padding: "14px 16px",
  background: "#f8fafc",
  border: "1px solid rgba(20, 36, 77, 0.06)",
} as const;
