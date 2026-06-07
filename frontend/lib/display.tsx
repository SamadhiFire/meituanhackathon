import type { ReactNode } from "react";

import type { PlanCard, PlanStop } from "./types";

export function formatPlanVersion(version: string) {
  const match = /^v(\d+)$/i.exec(version.trim());
  return match ? `第 ${match[1]} 版` : sanitizeVisibleText(version);
}

export function formatAudience(value: string) {
  const labels: Record<string, string> = {
    family: "家人亲子",
    friends: "朋友聚会",
    couple: "情侣约会",
  };
  return labels[value] ?? sanitizeVisibleText(value);
}

export function formatBudgetBand(value: string) {
  const labels: Record<string, string> = {
    low: "人均 50-100 元",
    mid: "人均 100-200 元",
    mid_high: "人均 200 元以上 / 不限",
  };
  return labels[value] ?? sanitizeVisibleText(value);
}

export function formatPriceBand(value: string) {
  const labels: Record<string, string> = {
    low: "低预算",
    mid: "中等预算",
    mid_high: "较高预算",
    high: "高预算",
  };
  return labels[value] ?? sanitizeVisibleText(value);
}

export function formatDistance(km: number, scope: PlanCard["distance_scope"] = "route_inner") {
  const label = scope === "origin_aware" ? "含出发地距离" : "路线内距离";
  return `${label} ${km} 公里`;
}

export function sanitizeVisibleText(text: string | null | undefined) {
  return String(text ?? "")
    .replace(/\bconfirm_execution\b/gi, "确认执行")
    .replace(/\bpartial_confirm\b/gi, "局部调整")
    .replace(/\bpartial_change\b/gi, "局部调整")
    .replace(/\bpre-check\b/gi, "预检查")
    .replace(/\bpre_check\b/gi, "预检查")
    .replace(/\bhold\b/gi, "资源锁定")
    .replace(/\bcommit\b/gi, "提交")
    .replace(/\bprobe_status\b/gi, "状态探测")
    .replace(/\bresume_execution\b/gi, "继续当前任务")
    .replace(/\baccept_fallback\b/gi, "选择备选方案")
    .replace(/\bowner_pays\b/gi, "我自己付")
    .replace(/\bsplit_bill\b/gi, "AA 分摊")
    .replace(/\bpending\b/gi, "待支付")
    .replace(/\bpaid\b/gi, "已支付")
    .replace(/\bexpired\b/gi, "已过期")
    .replace(/\bcancelled\b/gi, "已取消")
    .replace(/\bshort\b/gi, "2-3 小时")
    .replace(/\bhalf_day\b/gi, "半天")
    .replace(/\bfull_day\b/gi, "一整天")
    .replace(/\bnight\b/gi, "夜场")
    .replace(/\bafternoon\b/gi, "下午")
    .replace(/\bevening\b/gi, "傍晚")
    .replace(/\bmidday\b/gi, "中午")
    .replace(/\blate_night\b/gi, "深夜")
    .replace(/\bindoor_play\b/gi, "室内玩乐")
    .replace(/\beat_chat\b/gi, "吃饭聊天")
    .replace(/\bart_culture\b/gi, "看展文化")
    .replace(/\bwalk_and_shop\b/gi, "散步逛街")
    .replace(/\bSame area smooth route\b/gi, "同商圈顺路")
    .replace(/\bDifferent area but acceptable as fallback\b/gi, "跨商圈但可作为备选")
    .replace(/\bAcceptable with weather buffer\b/gi, "路线可接受，需预留天气缓冲")
    .replace(/\bDifferent area but acceptable\b/gi, "跨商圈但可接受")
    .replace(/\bRoute distance is controlled at about ([\d.]+) km\./gi, "路线内距离约 $1 公里。")
    .replace(/\bFallback budget fit is weaker, estimated cost is about ([\d.]+)\./gi, "备选方案预算匹配稍弱，预计约 ¥$1。")
    .replace(/\bBetter fit for the (.*?) audience profile\./gi, "更符合当前同行人群。")
    .replace(/\bfallback keeps a different route shape\b/gi, "备选方案保留不同路线形态")
    .replace(/\bstrongest current chain\b/gi, "当前综合排序更靠前")
    .replace(/\bweather is stable\b/gi, "天气稳定")
    .replace(/\bweather needs a buffer\b/gi, "天气需要留出缓冲")
    .replace(/\bhidden risks are manageable\b/gi, "隐藏风险可控")
    .replace(/\bhidden risks need pre-check\b/gi, "隐藏风险需要提前确认")
    .replace(/\bquick plan\b/gi, "快速方案")
    .replace(/\bcitywalk\b/gi, "城市漫步")
    .replace(/\bfriends\b/gi, "朋友聚会")
    .replace(/\bfamily\b/gi, "家人亲子")
    .replace(/\bcouple\b/gi, "情侣约会")
    .replace(/\bmid_high\b/gi, "人均 200 元以上 / 不限")
    .replace(/\bmid\b/gi, "人均 100-200 元")
    .replace(/\blow\b/gi, "人均 50-100 元")
    .replace(/\b(\d+(?:\.\d+)?)\s*km\b/gi, "$1 公里")
    .replace(/\bv(\d+)\b/gi, "第 $1 版")
    .replace(/\s*->\s*/g, " → ")
    .replace(/;\s*/g, "。");
}

export function planDisplayTitle(plan: PlanCard) {
  return sanitizeVisibleText(plan.display_title || plan.title);
}

export function getPlanTitleParts(plan: PlanCard) {
  return plan.stops.map((stop) => stop.name).slice(0, 3);
}

export function getPlanReadableTitle(plan: PlanCard) {
  return getPlanTitleParts(plan).join("、");
}

export function stopKindLabel(kind: string) {
  const labels: Record<string, string> = {
    activity: "游玩",
    restaurant: "餐厅",
    route: "路程",
    stay: "住宿",
    shopping: "购物",
    entertainment: "娱乐",
  };
  return labels[kind] ?? sanitizeVisibleText(kind);
}

export function stopKindIcon(kind: string) {
  if (kind === "restaurant") {
    return (
      <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" style={iconSvgStyle}>
        <path d="M6 3v6" />
        <path d="M9 3v6" />
        <path d="M6 9h3" />
        <path d="M7.5 9v8" />
        <path d="M14 3v14" />
        <path d="M12 3c2 1 2 4 2 6" />
      </svg>
    );
  }

  if (kind === "route") {
    return (
      <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" style={iconSvgStyle}>
        <path d="M5 15c2.4-6 7.6-4 10-10" />
        <path d="M5 15h4" />
        <path d="M5 15v-4" />
      </svg>
    );
  }

  if (kind === "stay") {
    return (
      <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" style={iconSvgStyle}>
        <path d="M3 11h14" />
        <path d="M4 11V6.5A2.5 2.5 0 0 1 6.5 4H13a3 3 0 0 1 3 3v4" />
        <path d="M4 11v5" />
        <path d="M16 11v5" />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" style={iconSvgStyle}>
      <path d="M6 7.5a4 4 0 0 1 8 0" />
      <path d="M5 9h10l-1 7H6L5 9Z" />
      <path d="M8 12h4" />
    </svg>
  );
}

export function renderSparkleIcon(): ReactNode {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true" fill="currentColor" style={iconSvgStyle}>
      <path d="M10 2l1.5 5.4L17 9l-5.5 1.6L10 16l-1.5-5.4L3 9l5.5-1.6L10 2Z" />
      <path d="M15 13l.6 2.2L18 16l-2.4.8L15 19l-.6-2.2L12 16l2.4-.8L15 13Z" />
    </svg>
  );
}

export function stopMetaItems(stop: PlanStop) {
  return [
    sanitizeVisibleText(stop.area),
    `${stop.duration_minutes} 分钟`,
    formatPriceBand(stop.price_band),
    stop.is_indoor ? "室内" : "室外",
  ];
}

const iconSvgStyle = {
  width: 13,
  height: 13,
  display: "block",
} as const;
