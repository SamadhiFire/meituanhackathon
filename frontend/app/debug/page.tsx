"use client";

import { useEffect, useMemo, useState } from "react";

import { ExecutionTimeline } from "../../components/execution-timeline";
import { Panel } from "../../components/panel";
import { StateSummary } from "../../components/state-summary";
import { getHealth, listConversations } from "../../lib/api";
import type { ConversationState, HealthResponse } from "../../lib/types";

export default function DebugPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [conversations, setConversations] = useState<ConversationState[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState("");

  const activeConversation = useMemo(
    () => conversations.find((item) => item.conversation_id === activeConversationId) ?? null,
    [activeConversationId, conversations],
  );

  useEffect(() => {
    void bootstrap();
  }, []);

  async function bootstrap() {
    setErrorMessage("");
    try {
      const [healthData, conversationList] = await Promise.all([
        getHealth(),
        listConversations(),
      ]);
      setHealth(healthData);
      setConversations(conversationList);
      setActiveConversationId(conversationList[0]?.conversation_id ?? null);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "调试页加载失败。");
    }
  }

  const latestTurn = activeConversation?.latest_turn ?? null;

  return (
    <main style={{ minHeight: "100vh", padding: "32px 18px 48px" }}>
      <div style={{ maxWidth: 1180, margin: "0 auto", display: "grid", gap: 18 }}>
        <header style={headerStyle}>
          <div>
            <a href="/" style={backLinkStyle}>
              返回正式页面
            </a>
            <h1 style={{ margin: "10px 0 8px", fontSize: 32 }}>前端调试页</h1>
            <p style={{ margin: 0, color: "#5b6477", lineHeight: 1.7 }}>
              这里保留状态摘要、执行时间线、事件和原始 JSON，主页面不再常驻展示这些调试信息。
            </p>
          </div>

          <div style={statusTagStyle}>
            {health ? `后端已连接 · ${health.status} · ${health.version}` : "正在检查后端"}
          </div>
        </header>

        {errorMessage ? <div style={errorStyle}>{errorMessage}</div> : null}

        <div className="debug-grid" style={debugGridStyle}>
          <Panel title="会话列表">
            <div style={{ display: "grid", gap: 10 }}>
              {conversations.map((conversation) => (
                <button
                  key={conversation.conversation_id}
                  type="button"
                  onClick={() => setActiveConversationId(conversation.conversation_id)}
                  style={{
                    ...conversationButtonStyle,
                    borderColor:
                      conversation.conversation_id === activeConversationId
                        ? "#f97316"
                        : "rgba(20, 36, 77, 0.1)",
                    background:
                      conversation.conversation_id === activeConversationId
                        ? "#fff7ed"
                        : "#ffffff",
                  }}
                >
                  <strong>{conversation.title}</strong>
                  <div style={{ marginTop: 6, color: "#667085", fontSize: 12 }}>
                    {conversation.members.length} 人 · {conversation.updated_at.slice(0, 16)}
                  </div>
                </button>
              ))}
            </div>
          </Panel>

          <section style={{ display: "grid", gap: 18 }}>
            <Panel title="状态摘要">
              {latestTurn ? (
                <StateSummary summary={latestTurn.state_summary} />
              ) : (
                <EmptyText text="当前会话还没有最新状态。" />
              )}
            </Panel>

            <Panel title="执行时间线">
              <ExecutionTimeline items={latestTurn?.payload.execution_timeline ?? []} />
            </Panel>

            <Panel title="事件">
              {latestTurn ? (
                <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 10 }}>
                  {latestTurn.events.map((event) => (
                    <li key={`${event.type}-${event.timestamp}`}>
                      <strong>{event.type}</strong>
                      <div style={{ color: "#667085", marginTop: 4 }}>{event.message}</div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyText text="这里会显示 router、scheduler、plan_generated、final 等事件。" />
              )}
            </Panel>

            <Panel title="原始 JSON">
              <pre style={jsonBlockStyle}>
                {JSON.stringify(
                  {
                    conversation: activeConversation,
                    latest_turn: latestTurn,
                  },
                  null,
                  2,
                )}
              </pre>
            </Panel>
          </section>
        </div>
      </div>
    </main>
  );
}

function EmptyText({ text }: { text: string }) {
  return <p style={{ margin: 0, color: "#5b6477", lineHeight: 1.7 }}>{text}</p>;
}

const headerStyle = {
  display: "grid",
  gap: 14,
  alignItems: "start",
} as const;

const backLinkStyle = {
  color: "#c2410c",
  fontWeight: 700,
  textDecoration: "none",
} as const;

const statusTagStyle = {
  justifySelf: "start",
  borderRadius: 999,
  padding: "10px 14px",
  background: "#fff7ed",
  border: "1px solid rgba(249, 115, 22, 0.14)",
  color: "#c2410c",
  fontWeight: 700,
} as const;

const errorStyle = {
  padding: "14px 16px",
  borderRadius: 18,
  background: "#fff1f2",
  border: "1px solid rgba(244, 63, 94, 0.22)",
  color: "#be123c",
} as const;

const debugGridStyle = {
  display: "grid",
  gridTemplateColumns: "minmax(260px, 320px) minmax(0, 1fr)",
  gap: 18,
  alignItems: "start",
} as const;

const conversationButtonStyle = {
  border: "1px solid rgba(20, 36, 77, 0.1)",
  borderRadius: 18,
  padding: "14px 16px",
  background: "#ffffff",
  textAlign: "left",
  cursor: "pointer",
} as const;

const jsonBlockStyle = {
  margin: 0,
  padding: 16,
  borderRadius: 16,
  background: "#172033",
  color: "#eff6ff",
  overflowX: "auto",
  fontSize: 12,
  lineHeight: 1.6,
} as const;
