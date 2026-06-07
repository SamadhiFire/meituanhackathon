import type { ExecutionTimelineItem } from "../lib/types";

type ExecutionTimelineProps = {
  items: ExecutionTimelineItem[];
};

export function ExecutionTimeline({ items }: ExecutionTimelineProps) {
  if (items.length === 0) {
    return (
      <p style={{ margin: 0, color: "#475467", lineHeight: 1.7 }}>
        当前还没有进入执行链。确认方案后，这里会按执行尝试分组展示
        `pre_check`、`hold`、`renew`、`commit`、`fallback`、`task_paused`
        等节点。
      </p>
    );
  }

  const attemptGroups = groupByAttempt(items);

  return (
    <div style={{ display: "grid", gap: 16 }}>
      {attemptGroups.map(([attempt, attemptItems]) => (
        <section key={`attempt-${attempt}`} style={attemptGroupStyle}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <strong>{`执行尝试 #${attempt}`}</strong>
            <span style={countBadgeStyle}>{`${attemptItems.length} 个节点`}</span>
          </div>

          <div style={{ display: "grid", gap: 12 }}>
            {attemptItems.map((item, index) => (
              <div
                key={`${item.step}-${item.timestamp}-${index}`}
                style={{
                  display: "grid",
                  gap: 8,
                  padding: "14px 16px",
                  borderRadius: 16,
                  border: `1px solid ${statusColor(item.status).border}`,
                  background: statusColor(item.status).background,
                }}
              >
                <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                  <strong>{item.step}</strong>
                  <span
                    style={{
                      padding: "4px 8px",
                      borderRadius: 999,
                      fontSize: 12,
                      background: "#ffffff",
                      color: statusColor(item.status).text,
                    }}
                  >
                    {item.status}
                  </span>
                  {item.code ? <span style={{ fontSize: 12, color: "#667085" }}>{item.code}</span> : null}
                </div>
                <div style={{ color: "#334155", lineHeight: 1.7 }}>{item.message}</div>
                <div style={{ color: "#64748b", fontSize: 12 }}>{item.timestamp}</div>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function groupByAttempt(items: ExecutionTimelineItem[]) {
  const grouped = new Map<number, ExecutionTimelineItem[]>();
  for (const item of items) {
    const bucket = grouped.get(item.attempt) ?? [];
    bucket.push(item);
    grouped.set(item.attempt, bucket);
  }
  return Array.from(grouped.entries()).sort((left, right) => left[0] - right[0]);
}

function statusColor(status: string) {
  if (status === "ok" || status === "success") {
    return {
      background: "rgba(16, 185, 129, 0.08)",
      border: "rgba(16, 185, 129, 0.18)",
      text: "#047857",
    };
  }

  if (status === "uncertain" || status === "warning" || status === "expired") {
    return {
      background: "rgba(245, 158, 11, 0.1)",
      border: "rgba(245, 158, 11, 0.2)",
      text: "#b45309",
    };
  }

  return {
    background: "rgba(239, 68, 68, 0.08)",
    border: "rgba(239, 68, 68, 0.18)",
    text: "#b91c1c",
  };
}

const attemptGroupStyle = {
  display: "grid",
  gap: 12,
  padding: 14,
  borderRadius: 18,
  background: "#f8fafc",
  border: "1px solid rgba(20, 36, 77, 0.06)",
} as const;

const countBadgeStyle = {
  padding: "4px 8px",
  borderRadius: 999,
  background: "#ffffff",
  color: "#1d4ed8",
  fontSize: 12,
} as const;
