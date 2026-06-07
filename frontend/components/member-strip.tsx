import { AssistantLogo } from "./assistant-logo";
import type { ConversationMember } from "../lib/types";

type MemberStripProps = {
  members: ConversationMember[];
  activeActorUserId: string;
};

export function MemberStrip({ members, activeActorUserId }: MemberStripProps) {
  const humanMembers = members.filter((member) => !member.is_ai);

  return (
    <div style={wrapperStyle} aria-label="同行成员">
      <div style={labelPillStyle}>
        <span style={labelDotStyle} />
        <span>{humanMembers.length} 人同行</span>
      </div>
      <div style={listStyle}>
        {members.map((member) => {
          const active = member.user_id === activeActorUserId && !member.is_ai;

          return (
            <div key={member.user_id} style={memberChipStyle(active, member.is_ai)}>
              {member.is_ai ? (
                <AssistantLogo size={24} />
              ) : (
                <div style={avatarStyle(active)}>{member.display_name.slice(0, 1)}</div>
              )}
              <span style={nameStyle(active)}>{member.display_name}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

const wrapperStyle = {
  display: "flex",
  alignItems: "center",
  gap: 8,
  minWidth: 0,
  overflowX: "auto",
  paddingBottom: 2,
} as const;

const labelPillStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 5,
  height: 28,
  padding: "0 9px",
  borderRadius: 999,
  background: "rgba(255,255,255,0.46)",
  border: "1px solid rgba(255,255,255,0.58)",
  color: "#7a7168",
  fontSize: 11,
  fontWeight: 500,
  whiteSpace: "nowrap",
  flexShrink: 0,
  boxShadow: "inset 0 1px 0 rgba(255,255,255,0.62)",
  backdropFilter: "blur(18px)",
  WebkitBackdropFilter: "blur(18px)",
} as const;

const labelDotStyle = {
  width: 5,
  height: 5,
  borderRadius: "50%",
  background: "#ff9a5c",
} as const;

const listStyle = {
  display: "flex",
  gap: 6,
  minWidth: 0,
} as const;

function memberChipStyle(active: boolean, isAi: boolean) {
  return {
    height: 32,
    display: "inline-flex",
    alignItems: "center",
    gap: 6,
    padding: "4px 9px 4px 5px",
    borderRadius: 999,
    border: `1px solid ${
      active ? "rgba(255, 122, 26, 0.18)" : "rgba(255,255,255,0.56)"
    }`,
    background: active
      ? "rgba(255, 246, 238, 0.68)"
      : isAi
        ? "rgba(255, 251, 245, 0.56)"
        : "rgba(255,255,255,0.46)",
    color: "#2a2521",
    boxShadow: active
      ? "0 8px 16px rgba(255, 122, 26, 0.08)"
      : "0 6px 14px rgba(43, 33, 19, 0.025)",
    backdropFilter: "blur(18px)",
    WebkitBackdropFilter: "blur(18px)",
    flexShrink: 0,
  } as const;
}

function avatarStyle(active: boolean) {
  return {
    width: 24,
    height: 24,
    borderRadius: "50%",
    display: "grid",
    placeItems: "center",
    background: active
      ? "linear-gradient(180deg, #ff9a63 0%, #ff762f 100%)"
      : "rgba(118,118,128,0.12)",
    color: active ? "#ffffff" : "#5f5850",
    fontSize: 11,
    fontWeight: 600,
    flexShrink: 0,
  } as const;
}

function nameStyle(active: boolean) {
  return {
    color: active ? "#171717" : "#5f5850",
    fontWeight: active ? 600 : 500,
    fontSize: 12,
    lineHeight: 1,
    whiteSpace: "nowrap",
  } as const;
}
