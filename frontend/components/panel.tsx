import type { ReactNode } from "react";

type PanelProps = {
  title: string;
  children: ReactNode;
};

export function Panel({ title, children }: PanelProps) {
  return (
    <section
      style={{
        background: "rgba(255, 255, 255, 0.92)",
        border: "1px solid rgba(22, 32, 51, 0.08)",
        borderRadius: 24,
        padding: 20,
        boxShadow: "0 20px 40px rgba(22, 32, 51, 0.06)",
      }}
    >
      <h2 style={{ marginTop: 0, marginBottom: 16, fontSize: 20 }}>{title}</h2>
      {children}
    </section>
  );
}
