import { AssistantLogo } from "./assistant-logo";

type AppTopBarProps = {
  mode: "landing" | "chat";
  brandName: string;
  contextLabel: string;
  onCreateConversation: () => void;
  onOpenDrawer: () => void;
};

export function AppTopBar({
  mode,
  brandName,
  contextLabel,
  onCreateConversation,
  onOpenDrawer,
}: AppTopBarProps) {
  return (
    <header style={headerStyle(mode)}>
      <button
        type="button"
        onClick={onCreateConversation}
        style={orbButtonStyle(mode)}
        aria-label="新建会话"
      >
        <span style={iconGlyphStyle}>+</span>
      </button>

      <div style={brandWrapStyle}>
        <AssistantLogo size={mode === "landing" ? 34 : 32} />
        <div style={{ minWidth: 0 }}>
          <div style={brandNameStyle(mode)}>{brandName}</div>
          <div style={contextLabelStyle(mode)}>{contextLabel}</div>
        </div>
      </div>

      <button
        type="button"
        onClick={onOpenDrawer}
        style={orbButtonStyle(mode)}
        aria-label="打开菜单"
      >
        <span style={menuIconStyle}>
          <span style={menuLineStyle} />
          <span style={menuLineStyle} />
          <span style={menuLineStyle} />
        </span>
      </button>
    </header>
  );
}

function headerStyle(mode: "landing" | "chat") {
  return {
    position: "relative",
    zIndex: 1,
    display: "grid",
    gridTemplateColumns: "42px minmax(0, 1fr) 42px",
    gap: 10,
    alignItems: "center",
    padding: mode === "landing" ? "7px 16px 8px" : "7px 16px 10px",
    background:
      mode === "landing"
        ? "transparent"
        : "linear-gradient(180deg, rgba(255, 252, 247, 0.96) 0%, rgba(255, 249, 241, 0.82) 100%)",
    borderBottom:
      mode === "landing" ? "none" : "1px solid rgba(23, 23, 23, 0.06)",
  } as const;
}

function orbButtonStyle(mode: "landing" | "chat") {
  return {
    width: 42,
    height: 42,
    border: "1px solid rgba(25, 21, 17, 0.06)",
    borderRadius: "50%",
    background:
      mode === "landing"
        ? "linear-gradient(180deg, rgba(255,255,255,0.88) 0%, rgba(255,249,242,0.78) 100%)"
        : "rgba(255,255,255,0.82)",
    color: "#171717",
    cursor: "pointer",
    display: "grid",
    placeItems: "center",
    boxShadow: "0 10px 22px rgba(29, 17, 6, 0.065)",
  } as const;
}

const brandWrapStyle = {
  display: "grid",
  gridTemplateColumns: "auto minmax(0, 1fr)",
  gap: 9,
  alignItems: "center",
  justifySelf: "center",
  minWidth: 0,
} as const;

function brandNameStyle(mode: "landing" | "chat") {
  return {
    color: "#171717",
    fontSize: mode === "landing" ? 17 : 16,
    fontWeight: 760,
    letterSpacing: "-0.03em",
    lineHeight: 1.2,
  } as const;
}

function contextLabelStyle(mode: "landing" | "chat") {
  return {
    color: mode === "landing" ? "#a0856c" : "#8b7c6a",
    fontSize: 10,
    lineHeight: 1.35,
    whiteSpace: "nowrap",
    overflow: "hidden",
    textOverflow: "ellipsis",
    marginTop: 2,
  } as const;
}

const iconGlyphStyle = {
  fontSize: 20,
  fontWeight: 500,
  lineHeight: 1,
} as const;

const menuIconStyle = {
  width: 15,
  display: "grid",
  gap: 3,
} as const;

const menuLineStyle = {
  width: "100%",
  height: 1.5,
  borderRadius: 999,
  background: "#171717",
} as const;
