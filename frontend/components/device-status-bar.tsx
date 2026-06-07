export function DeviceStatusBar() {
  return (
    <div style={barStyle} aria-hidden="true">
      <div style={timeStyle}>21:54</div>

      <div style={rightGroupStyle}>
        <span style={networkTextStyle}>4G</span>
        <span style={signalStyle}>
          <span style={signalBarStyle(0.42)} />
          <span style={signalBarStyle(0.58)} />
          <span style={signalBarStyle(0.74)} />
          <span style={signalBarStyle(0.92)} />
        </span>
        <span style={batteryWrapStyle}>
          <span style={batteryLevelStyle}>63</span>
          <span style={batteryCapStyle} />
        </span>
      </div>
    </div>
  );
}

const barStyle = {
  position: "relative",
  zIndex: 2,
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  padding: "13px 18px 5px",
  color: "#171717",
  fontSize: 12,
  fontWeight: 700,
  letterSpacing: "0.01em",
} as const;

const timeStyle = {
  fontSize: 13,
  fontWeight: 800,
} as const;

const rightGroupStyle = {
  display: "flex",
  alignItems: "center",
  gap: 7,
} as const;

const networkTextStyle = {
  fontSize: 11,
  color: "#3f3f46",
} as const;

const signalStyle = {
  display: "inline-flex",
  alignItems: "flex-end",
  gap: 2,
  height: 14,
} as const;

function signalBarStyle(heightRatio: number) {
  return {
    width: 3,
    height: `${Math.round(14 * heightRatio)}px`,
    borderRadius: 999,
    background: "#171717",
    opacity: heightRatio < 0.5 ? 0.5 : 1,
  } as const;
}

const batteryWrapStyle = {
  position: "relative",
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  minWidth: 30,
  height: 17,
  padding: "0 5px",
  borderRadius: 6,
  border: "1.5px solid rgba(23, 23, 23, 0.82)",
  fontSize: 10,
  fontWeight: 800,
} as const;

const batteryLevelStyle = {
  lineHeight: 1,
} as const;

const batteryCapStyle = {
  position: "absolute",
  right: -3,
  width: 2,
  height: 7,
  borderRadius: "0 2px 2px 0",
  background: "rgba(23, 23, 23, 0.82)",
} as const;
