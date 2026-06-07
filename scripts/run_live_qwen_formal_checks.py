from __future__ import annotations

import json
import os
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.main import app
from app.logging_store import logging_store
from app.state_store import state_store


def _post(client: TestClient, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload)
    response.raise_for_status()
    return response.json()


def _check(label: str, ok: bool, details: dict) -> dict:
    return {
        "label": label,
        "ok": ok,
        "details": details,
    }


def run() -> int:
    api_key = os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        print("Missing QWEN_API_KEY or DASHSCOPE_API_KEY.", file=sys.stderr)
        return 2

    state_store.reset()
    logging_store.reset()
    client = TestClient(app)
    report: list[dict] = []

    llm_health = client.get("/api/health/llm")
    llm_health.raise_for_status()
    llm_health_body = llm_health.json()
    report.append(
        _check(
            "llm_probe",
            bool(llm_health_body.get("reachable")),
            llm_health_body,
        )
    )

    first = _post(
        client,
        "/api/turn",
        {
            "text": "不想太折腾，别太贵，带家里人，室内点更安心",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    report.append(
        _check(
            "fuzzy_first_turn_understanding",
            first["next_ui_action"] == "confirm_plan",
            {
                "next_ui_action": first["next_ui_action"],
                "plan_title": (first["payload"]["main_plan"] or {}).get("title"),
                "assumptions": first["payload"]["assumptions"],
            },
        )
    )

    executed = _post(
        client,
        "/api/turn",
        {
            "text": "confirm_execution",
            "ui_action": "confirm_plan",
            "active_task_id": first["state_summary"]["active_task_id"],
            "plan_version": first["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
    )
    report.append(
        _check(
            "normal_execution_success",
            executed["next_ui_action"] == "show_result"
            and executed["state_summary"]["execution_status"] == "committed",
            {
                "next_ui_action": executed["next_ui_action"],
                "execution_status": executed["state_summary"]["execution_status"],
                "timeline_steps": [
                    item["step"] for item in executed["payload"]["execution_timeline"]
                ],
            },
        )
    )

    fuzzy_first = _post(
        client,
        "/api/turn",
        {
            "text": "想安排个舒服点的晚上",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    fuzzy_followup = _post(
        client,
        "/api/turn",
        {
            "text": "带家里人，别太折腾，室内点就行",
            "ui_action": "answer_clarification",
            "active_task_id": fuzzy_first["state_summary"]["active_task_id"],
            "plan_version": fuzzy_first["state_summary"]["plan_version"],
            "pending_question_id": fuzzy_first["payload"]["clarification"]["question_id"],
        },
    )
    report.append(
        _check(
            "fuzzy_multi_turn_understanding",
            fuzzy_followup["next_ui_action"] == "confirm_plan",
            {
                "next_ui_action": fuzzy_followup["next_ui_action"],
                "plan_title": (fuzzy_followup["payload"]["main_plan"] or {}).get("title"),
                "assumptions": fuzzy_followup["payload"]["assumptions"],
            },
        )
    )

    planned = _post(
        client,
        "/api/turn",
        {
            "text": "today sold_out plan",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    if planned["payload"]["clarification"]:
        planned = _post(
            client,
            "/api/turn",
            {
                "text": "friends",
                "ui_action": "answer_clarification",
                "active_task_id": planned["state_summary"]["active_task_id"],
                "plan_version": planned["state_summary"]["plan_version"],
                "pending_question_id": planned["payload"]["clarification"]["question_id"],
            },
        )
    sold_out = _post(
        client,
        "/api/turn",
        {
            "text": "confirm_execution",
            "ui_action": "confirm_plan",
            "active_task_id": planned["state_summary"]["active_task_id"],
            "plan_version": planned["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
    )
    report.append(
        _check(
            "exception_recovery_sold_out",
            sold_out["next_ui_action"] == "choose_fallback"
            and sold_out["payload"]["recovery"]["action"] == "switch_fallback",
            {
                "next_ui_action": sold_out["next_ui_action"],
                "recovery": sold_out["payload"]["recovery"],
            },
        )
    )

    conversation = _post(
        client,
        "/api/conversations",
        {
            "owner_user_id": "user_owner",
            "owner_name": "我",
            "title": "LLM 邀请续跑验证",
        },
    )
    conversation_id = conversation["conversation_id"]
    invited = _post(
        client,
        f"/api/conversations/{conversation_id}/invite",
        {
            "user_id": "user_friend",
            "display_name": "小王",
        },
    )
    _post(
        client,
        f"/api/conversations/{conversation_id}/turn",
        {
            "text": "@AI 今天下班后想和朋友一起吃饭再逛逛",
            "actor_user_id": "user_owner",
            "ui_action": "submit_text",
            "is_ai_mentioned": True,
            "active_task_id": invited["active_task_id"],
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    continued = _post(
        client,
        f"/api/conversations/{conversation_id}/turn",
        {
            "text": "friends",
            "actor_user_id": "user_friend",
            "ui_action": "answer_clarification",
            "is_ai_mentioned": True,
            "active_task_id": invited["active_task_id"],
            "plan_version": "v1",
            "pending_question_id": "audience_preference",
        },
    )
    report.append(
        _check(
            "invite_then_continue",
            continued["ai_triggered"] is True
            and continued["conversation"]["latest_turn"] is not None
            and continued["conversation"]["active_task_id"] == invited["active_task_id"],
            {
                "ai_triggered": continued["ai_triggered"],
                "active_task_id": continued["conversation"]["active_task_id"],
                "latest_turn_action": (
                    continued["conversation"]["latest_turn"]["next_ui_action"]
                    if continued["conversation"]["latest_turn"]
                    else None
                ),
            },
        )
    )

    success = all(item["ok"] for item in report)
    print(json.dumps({"success": success, "checks": report}, ensure_ascii=False, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(run())
