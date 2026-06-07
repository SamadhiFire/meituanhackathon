import type { ReactNode } from "react";

type BottomSheetProps = {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
};

export function BottomSheet({
  open,
  title,
  subtitle,
  onClose,
  children,
  footer,
}: BottomSheetProps) {
  if (!open) {
    return null;
  }

  return (
    <div className="overlay" onClick={onClose}>
      <div
        className="sheet-panel"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(event) => event.stopPropagation()}
      >
        <div style={handleStyle} />

        <div style={headerStyle}>
          <div>
            <h2 style={titleStyle}>{title}</h2>
            {subtitle ? <p style={subtitleStyle}>{subtitle}</p> : null}
          </div>
          <button type="button" onClick={onClose} style={closeButtonStyle}>
            关闭
          </button>
        </div>

        <div style={contentStyle}>{children}</div>

        {footer ? <div style={footerStyle}>{footer}</div> : null}
      </div>
    </div>
  );
}

const handleStyle = {
  flexShrink: 0,
  width: 38,
  height: 4,
  borderRadius: 999,
  background: "rgba(23,23,23,0.12)",
  margin: "10px auto 2px",
} as const;

const headerStyle = {
  flexShrink: 0,
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  gap: 10,
  alignItems: "start",
  padding: "10px 16px 12px",
  borderBottom: "1px solid rgba(23, 23, 23, 0.06)",
  background:
    "linear-gradient(180deg, rgba(255,253,249,0.98) 0%, rgba(255,247,239,0.92) 100%)",
} as const;

const titleStyle = {
  margin: 0,
  fontSize: 20,
  color: "#171717",
  letterSpacing: 0,
} as const;

const subtitleStyle = {
  margin: "4px 0 0",
  color: "#8b7c6a",
  fontSize: 12,
  lineHeight: 1.55,
} as const;

const closeButtonStyle = {
  border: "1px solid rgba(23, 23, 23, 0.06)",
  borderRadius: 999,
  padding: "7px 10px",
  background: "rgba(255,255,255,0.84)",
  color: "#171717",
  cursor: "pointer",
  fontSize: 12,
  fontWeight: 700,
  boxShadow: "0 8px 16px rgba(32, 22, 11, 0.05)",
} as const;

const contentStyle = {
  flex: 1,
  minHeight: 0,
  overflowY: "auto",
  overscrollBehavior: "contain",
  WebkitOverflowScrolling: "touch",
  padding: "14px 14px 28px",
} as const;

const footerStyle = {
  flexShrink: 0,
  display: "grid",
  gap: 8,
  padding: "12px 16px calc(18px + env(safe-area-inset-bottom))",
  borderTop: "1px solid rgba(23, 23, 23, 0.06)",
  background:
    "linear-gradient(180deg, rgba(255,255,255,0.72) 0%, rgba(255,253,249,0.98) 24%)",
  backdropFilter: "blur(14px)",
} as const;
