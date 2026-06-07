import { useState } from "react";

import type { ClarificationQuestion } from "../lib/types";

type ClarificationPanelProps = {
  question: ClarificationQuestion;
  submitting: boolean;
  onSelect: (value: string, questionId: string) => void;
};

export function ClarificationPanel({
  question,
  submitting,
  onSelect,
}: ClarificationPanelProps) {
  const [selectedOptionId, setSelectedOptionId] = useState<string | null>(null);

  return (
    <section style={panelStyle}>
      <div style={copyStyle}>
        <div style={eyebrowStyle}>继续收拢这次安排</div>
        <h3 style={titleStyle}>{question.title}</h3>
        <p style={promptStyle}>{question.prompt}</p>
      </div>

      <div style={optionStackStyle}>
        {question.options.map((option) => {
          const selected = selectedOptionId === option.id;
          return (
            <button
              key={option.id}
              type="button"
              disabled={submitting}
              onClick={() => {
                setSelectedOptionId(option.id);
                onSelect(option.value, question.question_id);
              }}
              style={optionButtonStyle(submitting, selected)}
            >
              <span style={optionLabelStyle}>{option.label}</span>
              <span style={checkIconStyle(selected)} aria-hidden="true">
                <svg viewBox="0 0 20 20" style={checkSvgStyle}>
                  <path
                    d="M5.2 10.4 8.4 13.5 14.8 6.8"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </span>
            </button>
          );
        })}
      </div>

      {question.allow_skip ? (
        <button
          type="button"
          disabled={submitting}
          onClick={() => onSelect("skip", question.question_id)}
          style={skipButtonStyle(submitting)}
        >
          信息先不补齐，直接给我一版快速方案
        </button>
      ) : null}
    </section>
  );
}

const panelStyle = {
  display: "grid",
  gap: 16,
} as const;

const copyStyle = {
  display: "grid",
  gap: 7,
} as const;

const eyebrowStyle = {
  color: "#ff6a2a",
  fontSize: 11,
  fontWeight: 620,
  letterSpacing: 0,
} as const;

const titleStyle = {
  margin: 0,
  color: "#171717",
  fontSize: 19,
  lineHeight: 1.26,
  fontWeight: 680,
  letterSpacing: 0,
} as const;

const promptStyle = {
  margin: 0,
  color: "#6d655e",
  fontSize: 13,
  lineHeight: 1.68,
  fontWeight: 400,
} as const;

const optionStackStyle = {
  display: "grid",
  gap: 12,
} as const;

function optionButtonStyle(disabled: boolean, selected: boolean) {
  return {
    border: selected
      ? "1px solid rgba(255, 106, 42, 0.22)"
      : "1px solid rgba(23, 23, 23, 0.06)",
    borderRadius: 18,
    padding: "16px 17px",
    background: selected
      ? "linear-gradient(180deg, rgba(255,255,255,0.96) 0%, rgba(255,247,241,0.92) 100%)"
      : "rgba(255,255,255,0.88)",
    textAlign: "left",
    cursor: disabled ? "not-allowed" : "pointer",
    color: "#171717",
    lineHeight: 1.45,
    fontWeight: 520,
    display: "grid",
    gridTemplateColumns: "minmax(0, 1fr) 24px",
    alignItems: "center",
    gap: 16,
    minHeight: 58,
    boxShadow: selected
      ? "0 12px 26px rgba(255, 106, 42, 0.08)"
      : "0 8px 18px rgba(28, 20, 12, 0.035)",
    opacity: disabled && !selected ? 0.72 : 1,
  } as const;
}

function skipButtonStyle(disabled: boolean) {
  return {
    justifySelf: "start",
    border: "1px dashed rgba(255, 106, 42, 0.26)",
    borderRadius: 999,
    padding: "10px 15px",
    background: "rgba(255, 255, 255, 0.38)",
    color: "#ff6a2a",
    cursor: disabled ? "not-allowed" : "pointer",
    fontSize: 12,
    fontWeight: 620,
  } as const;
}

const optionLabelStyle = {
  minWidth: 0,
  fontSize: 14,
  fontWeight: 560,
  color: "#1f1a16",
} as const;

function checkIconStyle(selected: boolean) {
  return {
    width: 24,
    height: 24,
    borderRadius: "50%",
    display: "grid",
    placeItems: "center",
    color: selected ? "#ffffff" : "rgba(122, 113, 104, 0.42)",
    background: selected
      ? "linear-gradient(180deg, #ff8c52 0%, #ff6a2a 100%)"
      : "rgba(245, 244, 242, 0.72)",
    border: selected ? "none" : "1px solid rgba(255,255,255,0.72)",
    boxShadow: selected
      ? "0 8px 16px rgba(255, 106, 42, 0.18)"
      : "inset 0 1px 0 rgba(255,255,255,0.82), 0 5px 12px rgba(30, 23, 17, 0.05)",
    backdropFilter: "blur(14px)",
    WebkitBackdropFilter: "blur(14px)",
  } as const;
}

const checkSvgStyle = {
  width: 14,
  height: 14,
} as const;
