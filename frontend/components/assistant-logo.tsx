type AssistantLogoProps = {
  size?: number;
};

export function AssistantLogo({ size = 36 }: AssistantLogoProps) {
  return (
    <div
      style={{
        width: size,
        height: size,
        position: "relative",
        borderRadius: size * 0.36,
        background:
          "linear-gradient(145deg, #fff3bd 0%, #ffd22e 42%, #ff7a1a 100%)",
        padding: Math.max(2, size * 0.08),
        boxShadow:
          "0 12px 24px rgba(255, 106, 42, 0.14), inset 0 1px 1px rgba(255,255,255,0.7)",
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: -4,
          borderRadius: size * 0.42,
          background:
            "radial-gradient(circle, rgba(255, 210, 46, 0.34) 0%, rgba(255, 210, 46, 0) 72%)",
          filter: "blur(6px)",
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "relative",
          zIndex: 1,
          width: "100%",
          height: "100%",
          borderRadius: size * 0.3,
          display: "grid",
          placeItems: "center",
          background: "linear-gradient(180deg, rgba(255,255,255,0.96) 0%, rgba(255,250,245,0.92) 100%)",
          color: "#ff6418",
          fontSize: Math.max(10, size * 0.28),
          fontWeight: 800,
          letterSpacing: "-0.02em",
          boxShadow: "inset 0 1px 0 rgba(255,255,255,0.9)",
        }}
      >
        团
      </div>
    </div>
  );
}
