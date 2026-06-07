from __future__ import annotations

import http.cookiejar
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError


REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas import (  # noqa: E402
    GroupTurnResponse,
    HealthResponse,
    LLMHealthResponse,
    PaymentSplitResponse,
    TurnResponse,
)


BASE_URL = os.getenv("AUDIT_BASE_URL", "http://127.0.0.1:8000")
PYTHON_EXE = os.getenv("AUDIT_PYTHON", sys.executable)
REPEAT_COUNT = int(os.getenv("AUDIT_REPEAT_COUNT", "3"))
REQUEST_TIMEOUT_SECONDS = float(os.getenv("AUDIT_REQUEST_TIMEOUT", "120"))


@dataclass
class LiveApiSession:
    base_url: str

    def __post_init__(self) -> None:
        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar)
        )

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with self.opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                body = response.read().decode("utf-8")
                return json.loads(body)
        except (TimeoutError, urllib.error.URLError) as exc:
            if path == "/api/turn":
                return _failed_turn_response(f"{type(exc).__name__}: {exc}")
            raise

    def get(self, path: str) -> dict[str, Any]:
        return self.request("GET", path)

    def post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", path, payload)


def _ok(label: str, ok: bool, details: dict[str, Any]) -> dict[str, Any]:
    return {"label": label, "ok": ok, "details": details}


def _validate_model(model_cls, payload: dict[str, Any]) -> list[str]:
    try:
        model_cls.model_validate(payload)
        return []
    except ValidationError as exc:
        return [item["msg"] for item in exc.errors()]


def _validate_turn_protocol(body: dict[str, Any]) -> list[str]:
    if "__request_error__" in body:
        return [body["__request_error__"]]
    errors = _validate_model(TurnResponse, body)
    payload = body.get("payload") or {}
    next_ui_action = body.get("next_ui_action")

    if next_ui_action in {"answer_clarification", "manual_confirm"}:
        clarification = payload.get("clarification")
        if not clarification:
            errors.append("missing clarification payload")
        else:
            for field in ("question_id", "title", "prompt", "options"):
                if not clarification.get(field):
                    errors.append(f"clarification missing {field}")

    if payload.get("main_plan") is not None:
        if payload.get("fallback_plan") is None:
            errors.append("missing fallback_plan while main_plan exists")
        if payload.get("explanation") is None:
            errors.append("missing explanation while main_plan exists")
        if "assumptions" not in payload:
            errors.append("missing assumptions while main_plan exists")

    if payload.get("route_type") == "partial_confirmation":
        for field in ("accepted_nodes", "rejected_nodes", "locked_subchains"):
            if field not in payload:
                errors.append(f"missing {field} on partial confirmation")

    return errors


def _validate_group_turn_protocol(body: dict[str, Any]) -> list[str]:
    errors = _validate_model(GroupTurnResponse, body)
    if body.get("turn_response") is not None:
        errors.extend(_validate_turn_protocol(body["turn_response"]))
    return errors


def _turn_payload(
    *,
    text: str,
    ui_action: str = "submit_text",
    active_task_id: str | None = None,
    plan_version: str | None = None,
    pending_question_id: str | None = None,
    selected_plan_id: str | None = None,
    partial_confirm: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "text": text,
        "ui_action": ui_action,
        "active_task_id": active_task_id,
        "plan_version": plan_version,
        "pending_question_id": pending_question_id,
        "selected_plan_id": selected_plan_id,
        "partial_confirm": partial_confirm,
    }


def _failed_turn_response(message: str) -> dict[str, Any]:
    return {
        "assistant_message": "",
        "state_summary": {
            "session_id": "request_error",
            "active_task_id": "request_error",
            "plan_version": "v0",
            "router_confidence": 0.0,
            "replan_count": 0,
            "execution_status": "request_error",
            "expires_at": None,
            "renew_count": 0,
            "uncertain_count": 0,
            "pause_reason": message,
            "chaos_mode": False,
        },
        "next_ui_action": "answer_clarification",
        "payload": {
            "route_type": None,
            "clarification": None,
            "main_plan": None,
            "fallback_plan": None,
            "explanation": None,
            "assumptions": [],
            "accepted_nodes": [],
            "rejected_nodes": [],
            "locked_subchains": [],
            "requested_change_scope": None,
            "scenario_id": None,
            "chaos_mode": False,
            "chaos_profile": None,
            "conflict_flags": [],
            "change_history": [],
            "execution_timeline": [],
            "execution_result": None,
            "recovery": None,
            "mock_results": {},
        },
        "events": [],
        "__request_error__": message,
    }


def _group_turn_payload(
    *,
    text: str,
    actor_user_id: str,
    ui_action: str = "submit_text",
    is_ai_mentioned: bool = True,
    active_task_id: str | None = None,
    plan_version: str | None = None,
    pending_question_id: str | None = None,
    selected_plan_id: str | None = None,
    partial_confirm: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = _turn_payload(
        text=text,
        ui_action=ui_action,
        active_task_id=active_task_id,
        plan_version=plan_version,
        pending_question_id=pending_question_id,
        selected_plan_id=selected_plan_id,
        partial_confirm=partial_confirm,
    )
    payload["actor_user_id"] = actor_user_id
    payload["is_ai_mentioned"] = is_ai_mentioned
    return payload


def _fresh_plan_context(
    session: LiveApiSession,
    *,
    first_text: str = "今晚安排一下，预算300左右，最好室内",
    clarification_answer: str = "friends",
) -> tuple[dict[str, Any], dict[str, Any]]:
    first = session.post(
        "/api/turn",
        _turn_payload(text=first_text),
    )
    if first["next_ui_action"] != "answer_clarification":
        return first, first

    second = session.post(
        "/api/turn",
        _turn_payload(
            text=clarification_answer,
            ui_action="answer_clarification",
            active_task_id=first["state_summary"]["active_task_id"],
            plan_version=first["state_summary"]["plan_version"],
            pending_question_id=first["payload"]["clarification"]["question_id"],
        ),
    )
    return first, second


def _isolated_resilience_run(mode: str) -> dict[str, Any]:
    env = os.environ.copy()
    env["ALLOW_LIVE_LLM_IN_TESTS"] = "true"
    env.setdefault("PYTHONIOENCODING", "utf-8")

    mode_snippets = {
        "missing_key": """
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path('backend').resolve()))
from fastapi.testclient import TestClient
from app.main import app
os.environ['QWEN_API_KEY'] = ''
os.environ['DASHSCOPE_API_KEY'] = ''
client = TestClient(app)
health = client.get('/api/health/llm')
turn = client.post('/api/turn', json={'text':'今天下班后想和朋友一起吃饭再逛逛','ui_action':'submit_text','active_task_id':None,'plan_version':None,'pending_question_id':None})
print(json.dumps({'health': health.json(), 'turn_status_code': turn.status_code, 'turn_body': turn.json()}, ensure_ascii=False))
""",
        "wrong_endpoint": """
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path('backend').resolve()))
from fastapi.testclient import TestClient
from app.main import app
os.environ['QWEN_API_KEY'] = 'test-key'
os.environ['QWEN_CHAT_COMPLETIONS_URL'] = 'http://127.0.0.1:9/bad'
client = TestClient(app)
health = client.get('/api/health/llm')
turn = client.post('/api/turn', json={'text':'预算300，最好室内','ui_action':'submit_text','active_task_id':None,'plan_version':None,'pending_question_id':None})
print(json.dumps({'health': health.json(), 'turn_status_code': turn.status_code, 'turn_body': turn.json()}, ensure_ascii=False))
""",
        "timeout": """
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
sys.path.insert(0, str(Path('backend').resolve()))

class SlowHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        time.sleep(0.5)
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(b'{"choices":[{"message":{"content":"OK"}}]}')

    def log_message(self, format, *args):
        return

server = HTTPServer(('127.0.0.1', 0), SlowHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
os.environ['QWEN_API_KEY'] = 'test-key'
os.environ['QWEN_CHAT_COMPLETIONS_URL'] = f'http://127.0.0.1:{server.server_port}/slow'
os.environ['QWEN_TIMEOUT_SECONDS'] = '0.1'

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
health = client.get('/api/health/llm')
turn = client.post('/api/turn', json={'text':'今天下班后想和朋友一起吃饭再逛逛','ui_action':'submit_text','active_task_id':None,'plan_version':None,'pending_question_id':None})
server.shutdown()
print(json.dumps({'health': health.json(), 'turn_status_code': turn.status_code, 'turn_body': turn.json()}, ensure_ascii=False))
""",
    }

    completed = subprocess.run(
        [PYTHON_EXE, "-c", mode_snippets[mode]],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        return {
            "ok": False,
            "details": {
                "returncode": completed.returncode,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            },
        }
    payload = json.loads(completed.stdout.strip().splitlines()[-1])
    health = payload["health"]
    turn_body = payload["turn_body"]
    errors = _validate_turn_protocol(turn_body)
    if mode == "missing_key":
        ok = (
            health["enabled"] is False
            and health["error"] == "missing_api_key"
            and payload["turn_status_code"] == 200
            and not errors
        )
    else:
        ok = (
            health["enabled"] is True
            and health["reachable"] is False
            and bool(health["error"])
            and payload["turn_status_code"] == 200
            and not errors
        )
    return {"ok": ok, "details": payload | {"turn_protocol_errors": errors}}


def _run_route_regression() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    llm_cases = {
        "new_task": [
            "帮我安排一下今晚",
            "今天晚上怎么安排好",
            "下班后想出去转转",
        ],
        "clarification_answer": [
            "朋友",
            "和朋友一起",
            "朋友聚会",
        ],
        "update_constraints": [
            "预算300，最好室内",
            "控制在300左右，室内优先",
            "别超300，尽量安排室内",
        ],
        "explain_request": [
            "为什么推荐这一版",
            "解释一下你为什么这么排",
            "这版方案的理由是什么",
        ],
        "pause_request": [
            "先暂停一下，稍后继续",
            "先放一放，晚点继续",
            "这个先挂起，回头再说",
        ],
        "new_task_vs_old_task": [
            "另外再给我做一套情侣版",
            "再来一套适合约会的版本",
            "换成情侣约会版给我看看",
        ],
    }
    deterministic_cases = {
        "confirm_plan": [
            "确认执行",
            "就按这个来",
            "可以，执行吧",
        ],
        "partial_confirm": [
            "餐厅保留，活动换一个",
            "吃饭方案别动，后面的活动重排",
            "餐厅先锁住，娱乐部分换掉",
        ],
        "resume_task": [
            "继续刚才那条",
            "恢复这条任务",
            "接着往下执行",
        ],
    }

    results: list[dict[str, Any]] = []
    llm_turn_count = 0
    stable_schema_count = 0

    def record(
        *,
        category: str,
        variant: str,
        repeat_index: int,
        body: dict[str, Any],
        ok: bool,
        extra: dict[str, Any],
    ) -> None:
        nonlocal stable_schema_count
        protocol_errors = _validate_turn_protocol(body)
        if not protocol_errors:
            stable_schema_count += 1
        results.append(
            {
                "category": category,
                "variant": variant,
                "repeat": repeat_index,
                "ok": ok and not protocol_errors,
                "route_type": body["payload"]["route_type"],
                "next_ui_action": body["next_ui_action"],
                "plan_version": body["state_summary"]["plan_version"],
                "protocol_errors": protocol_errors,
                **extra,
            }
        )

    for repeat_index in range(1, REPEAT_COUNT + 1):
        for variant in llm_cases["new_task"]:
            llm_turn_count += 1
            session = LiveApiSession(BASE_URL)
            body = session.post("/api/turn", _turn_payload(text=variant))
            record(
                category="new_task",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "new_task"
                and body["next_ui_action"] in {"answer_clarification", "confirm_plan"},
                extra={"active_task_id_changed": None},
            )

        for variant in llm_cases["clarification_answer"]:
            llm_turn_count += 1
            session = LiveApiSession(BASE_URL)
            first = session.post("/api/turn", _turn_payload(text="今晚安排一下，预算300左右，最好室内"))
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    ui_action="answer_clarification",
                    active_task_id=first["state_summary"]["active_task_id"],
                    plan_version=first["state_summary"]["plan_version"],
                    pending_question_id=first["payload"]["clarification"]["question_id"],
                ),
            )
            record(
                category="clarification_answer",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "clarification_answer"
                and body["next_ui_action"] == "confirm_plan",
                extra={"active_task_id_changed": False},
            )

        for variant in llm_cases["update_constraints"]:
            llm_turn_count += 1
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                ),
            )
            record(
                category="update_constraints",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "update_constraints"
                and body["next_ui_action"] == "confirm_plan"
                and body["state_summary"]["plan_version"] != planned["state_summary"]["plan_version"],
                extra={"active_task_id_changed": False},
            )

        for variant in llm_cases["explain_request"]:
            llm_turn_count += 1
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                ),
            )
            record(
                category="explain_request",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "explain_request"
                and body["next_ui_action"] == "confirm_plan"
                and body["state_summary"]["plan_version"] == planned["state_summary"]["plan_version"],
                extra={"active_task_id_changed": False},
            )

        for variant in llm_cases["pause_request"]:
            llm_turn_count += 1
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                ),
            )
            record(
                category="pause_request",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "pause_request"
                and body["next_ui_action"] == "task_paused",
                extra={"active_task_id_changed": False},
            )

        for variant in llm_cases["new_task_vs_old_task"]:
            llm_turn_count += 1
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                ),
            )
            record(
                category="new_task_vs_old_task",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "new_task"
                and body["state_summary"]["active_task_id"] != planned["state_summary"]["active_task_id"],
                extra={
                    "active_task_id_changed": body["state_summary"]["active_task_id"]
                    != planned["state_summary"]["active_task_id"]
                },
            )

        for variant in deterministic_cases["confirm_plan"]:
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    ui_action="confirm_plan",
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                ),
            )
            record(
                category="confirm_plan",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "confirm_execution"
                and body["next_ui_action"] in {"show_result", "hold_expiring", "choose_fallback", "manual_confirm", "task_paused"},
                extra={"active_task_id_changed": False},
            )

        for variant in deterministic_cases["partial_confirm"]:
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    ui_action="partial_confirm",
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                    partial_confirm={
                        "accepted_nodes": ["restaurant"],
                        "rejected_nodes": ["activity"],
                        "locked_subchains": ["restaurant"],
                        "requested_change_scope": "activity_only",
                    },
                ),
            )
            record(
                category="partial_confirm",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "partial_confirmation"
                and body["payload"]["accepted_nodes"] == ["restaurant"]
                and body["payload"]["rejected_nodes"] == ["activity"]
                and body["payload"]["locked_subchains"] == ["restaurant"],
                extra={"active_task_id_changed": False},
            )

        for variant in deterministic_cases["resume_task"]:
            session = LiveApiSession(BASE_URL)
            _, planned = _fresh_plan_context(session)
            timeout_plan = session.post(
                "/api/turn",
                _turn_payload(
                    text="confirm_execution",
                    ui_action="confirm_plan",
                    active_task_id=planned["state_summary"]["active_task_id"],
                    plan_version=planned["state_summary"]["plan_version"],
                ),
            )
            body = session.post(
                "/api/turn",
                _turn_payload(
                    text=variant,
                    ui_action="resume_task",
                    active_task_id=timeout_plan["state_summary"]["active_task_id"],
                    plan_version=timeout_plan["state_summary"]["plan_version"],
                ),
            )
            record(
                category="resume_task",
                variant=variant,
                repeat_index=repeat_index,
                body=body,
                ok=body["payload"]["route_type"] == "resume_task",
                extra={"active_task_id_changed": False},
            )

    summary: dict[str, Any] = {
        "llm_turn_count": llm_turn_count,
        "stable_schema_count": stable_schema_count,
        "target_stable_schema_count": 50,
    }
    for category in list(llm_cases.keys()) + list(deterministic_cases.keys()):
        items = [item for item in results if item["category"] == category]
        summary[category] = {
            "total": len(items),
            "passed": sum(1 for item in items if item["ok"]),
        }

    summary["overall_ok"] = (
        llm_turn_count >= 50
        and stable_schema_count == len(results)
        and all(item["ok"] for item in results)
    )
    return summary, results


def _run_single_user_flow() -> dict[str, Any]:
    session = LiveApiSession(BASE_URL)
    results = []

    first = session.post(
        "/api/turn",
        _turn_payload(text="今晚安排一下，预算300左右"),
    )
    results.append(
        _ok(
            "single_flow_step_1_fuzzy_to_clarification",
            first["next_ui_action"] == "answer_clarification",
            {
                "next_ui_action": first["next_ui_action"],
                "question_id": (first["payload"]["clarification"] or {}).get("question_id"),
            },
        )
    )

    second = session.post(
        "/api/turn",
        _turn_payload(
            text="friends",
            ui_action="answer_clarification",
            active_task_id=first["state_summary"]["active_task_id"],
            plan_version=first["state_summary"]["plan_version"],
            pending_question_id=first["payload"]["clarification"]["question_id"],
        ),
    )
    results.append(
        _ok(
            "single_flow_step_2_clarification_to_v1",
            second["next_ui_action"] == "confirm_plan"
            and second["state_summary"]["plan_version"] == "v1",
            {
                "next_ui_action": second["next_ui_action"],
                "plan_version": second["state_summary"]["plan_version"],
                "active_task_id": second["state_summary"]["active_task_id"],
                "pending_question_id": second["state_summary"].get("pending_question_id"),
            },
        )
    )

    third = session.post(
        "/api/turn",
        _turn_payload(
            text="最好室内",
            active_task_id=second["state_summary"]["active_task_id"],
            plan_version=second["state_summary"]["plan_version"],
        ),
    )
    results.append(
        _ok(
            "single_flow_step_3_patch_to_v2",
            third["next_ui_action"] == "confirm_plan"
            and third["state_summary"]["plan_version"] == "v2",
            {
                "next_ui_action": third["next_ui_action"],
                "plan_version": third["state_summary"]["plan_version"],
                "replan_count": third["state_summary"]["replan_count"],
            },
        )
    )

    fourth = session.post(
        "/api/turn",
        _turn_payload(
            text="为什么推荐这一版",
            active_task_id=third["state_summary"]["active_task_id"],
            plan_version=third["state_summary"]["plan_version"],
        ),
    )
    results.append(
        _ok(
            "single_flow_step_4_explain_without_bump",
            fourth["payload"]["route_type"] == "explain_request"
            and fourth["state_summary"]["plan_version"] == third["state_summary"]["plan_version"],
            {
                "route_type": fourth["payload"]["route_type"],
                "plan_version": fourth["state_summary"]["plan_version"],
                "replan_count": fourth["state_summary"]["replan_count"],
            },
        )
    )

    fifth = session.post(
        "/api/turn",
        _turn_payload(
            text="确认执行",
            ui_action="confirm_plan",
            active_task_id=fourth["state_summary"]["active_task_id"],
            plan_version=fourth["state_summary"]["plan_version"],
        ),
    )
    results.append(
        _ok(
            "single_flow_step_5_confirm_to_execute",
            fifth["payload"]["route_type"] == "confirm_execution"
            and fifth["next_ui_action"] in {"show_result", "hold_expiring", "choose_fallback", "manual_confirm", "task_paused"},
            {
                "route_type": fifth["payload"]["route_type"],
                "next_ui_action": fifth["next_ui_action"],
                "execution_status": fifth["state_summary"]["execution_status"],
            },
        )
    )

    quick_session = LiveApiSession(BASE_URL)
    quick_first = quick_session.post(
        "/api/turn",
        _turn_payload(text="帮我安排一下今晚"),
    )
    quick_second = quick_session.post(
        "/api/turn",
        _turn_payload(
            text="skip",
            ui_action="answer_clarification",
            active_task_id=quick_first["state_summary"]["active_task_id"],
            plan_version=quick_first["state_summary"]["plan_version"],
            pending_question_id=quick_first["payload"]["clarification"]["question_id"],
        ),
    )
    results.append(
        _ok(
            "single_flow_quick_plan",
            quick_second["next_ui_action"] == "confirm_plan"
            and bool(quick_second["payload"]["assumptions"]),
            {
                "next_ui_action": quick_second["next_ui_action"],
                "assumptions": quick_second["payload"]["assumptions"],
            },
        )
    )

    return {"ok": all(item["ok"] for item in results), "checks": results}


def _run_execution_recovery() -> dict[str, Any]:
    scenarios = [
        {
            "label": "sold_out",
            "prompt": "today sold_out plan",
            "expected_action": "choose_fallback",
            "expected_recovery_action": "switch_fallback",
        },
        {
            "label": "hold_fail",
            "prompt": "today hold_fail plan",
            "expected_action": "choose_fallback",
            "expected_recovery_action": "switch_fallback",
        },
        {
            "label": "timeout_hold_expiring",
            "prompt": "today timeout plan",
            "expected_action": "hold_expiring",
            "expected_recovery_action": None,
        },
        {
            "label": "full_chain_failure",
            "prompt": "today full_chain_failure plan",
            "expected_action": "manual_confirm",
            "expected_recovery_action": "compensate",
        },
        {
            "label": "chaos",
            "prompt": "today plan chaos",
            "expected_action": "task_paused",
            "expected_recovery_action": "task_pause",
        },
    ]

    results = []
    for scenario in scenarios:
        session = LiveApiSession(BASE_URL)
        _, planned = _fresh_plan_context(session, first_text=scenario["prompt"])
        execute = session.post(
            "/api/turn",
            _turn_payload(
                text="confirm_execution",
                ui_action="confirm_plan",
                active_task_id=planned["state_summary"]["active_task_id"],
                plan_version=planned["state_summary"]["plan_version"],
            ),
        )
        timeline_steps = [item["step"] for item in execute["payload"]["execution_timeline"]]
        recovery = execute["payload"]["recovery"]
        ok = execute["next_ui_action"] == scenario["expected_action"]
        if scenario["expected_recovery_action"] is not None:
            ok = ok and recovery is not None and recovery["action"] == scenario["expected_recovery_action"]
        results.append(
            _ok(
                f"execution_{scenario['label']}",
                ok,
                {
                    "next_ui_action": execute["next_ui_action"],
                    "execution_status": execute["state_summary"]["execution_status"],
                    "timeline_steps": timeline_steps,
                    "recovery": recovery,
                },
            )
        )

        if scenario["label"] == "timeout_hold_expiring":
            resume = session.post(
                "/api/turn",
                _turn_payload(
                    text="resume_execution",
                    ui_action="resume_task",
                    active_task_id=execute["state_summary"]["active_task_id"],
                    plan_version=execute["state_summary"]["plan_version"],
                ),
            )
            results.append(
                _ok(
                    "execution_timeout_renew",
                    any(item["step"] == "renew" for item in resume["payload"]["execution_timeline"]),
                    {
                        "next_ui_action": resume["next_ui_action"],
                        "timeline_steps": [item["step"] for item in resume["payload"]["execution_timeline"]],
                    },
                )
            )

            expired_session = LiveApiSession(BASE_URL)
            _, expired_planned = _fresh_plan_context(expired_session, first_text=scenario["prompt"])
            expired_execute = expired_session.post(
                "/api/turn",
                _turn_payload(
                    text="confirm_execution",
                    ui_action="confirm_plan",
                    active_task_id=expired_planned["state_summary"]["active_task_id"],
                    plan_version=expired_planned["state_summary"]["plan_version"],
                ),
            )
            time.sleep(7)
            expired_resume = expired_session.post(
                "/api/turn",
                _turn_payload(
                    text="resume_execution",
                    ui_action="resume_task",
                    active_task_id=expired_execute["state_summary"]["active_task_id"],
                    plan_version=expired_execute["state_summary"]["plan_version"],
                ),
            )
            results.append(
                _ok(
                    "execution_plan_expired_not_committed",
                    expired_resume["next_ui_action"] == "manual_confirm"
                    and (expired_resume["payload"]["recovery"] or {}).get("failure_code")
                    == "PLAN_EXPIRED_NOT_COMMITTED"
                    and any(
                        item["step"] == "plan_expired_not_committed"
                        for item in expired_resume["payload"]["execution_timeline"]
                    ),
                    {
                        "next_ui_action": expired_resume["next_ui_action"],
                        "timeline_steps": [
                            item["step"] for item in expired_resume["payload"]["execution_timeline"]
                        ],
                        "recovery": expired_resume["payload"]["recovery"],
                    },
                )
            )

    return {"ok": all(item["ok"] for item in results), "checks": results}


def _run_group_collaboration_and_payment() -> dict[str, Any]:
    session = LiveApiSession(BASE_URL)
    conversation = session.post(
        "/api/conversations",
        {"owner_user_id": "user_owner", "owner_name": "我", "title": f"验收群聊-{int(time.time())}"},
    )
    conversation_id = conversation["conversation_id"]
    results = [
        _ok(
            "group_initial_members",
            len(conversation["members"]) == 2
            and [member["role"] for member in conversation["members"]] == ["ai", "owner"],
            {"members": conversation["members"]},
        )
    ]

    invited = session.post(
        f"/api/conversations/{conversation_id}/invite",
        {"user_id": "user_friend", "display_name": "小王"},
    )
    results.append(
        _ok(
            "group_invite_member",
            any(member["user_id"] == "user_friend" for member in invited["members"]),
            {"members": invited["members"]},
        )
    )

    silent = session.post(
        f"/api/conversations/{conversation_id}/turn",
        _group_turn_payload(
            text="我六点半后才有空",
            actor_user_id="user_friend",
            is_ai_mentioned=False,
        ),
    )
    results.append(
        _ok(
            "group_plain_message_no_trigger",
            silent["ai_triggered"] is False and silent["turn_response"] is None,
            {"ai_triggered": silent["ai_triggered"], "error_message": silent["error_message"]},
        )
    )

    owner_first = session.post(
        f"/api/conversations/{conversation_id}/turn",
        _group_turn_payload(
            text="@AI 今天晚上和朋友吃饭再逛逛，预算300左右，最好室内",
            actor_user_id="user_owner",
            is_ai_mentioned=True,
        ),
    )
    group_errors = _validate_group_turn_protocol(owner_first)
    results.append(
        _ok(
            "group_owner_trigger_plan",
            owner_first["ai_triggered"] is True and not group_errors,
            {
                "ai_triggered": owner_first["ai_triggered"],
                "next_ui_action": owner_first["turn_response"]["next_ui_action"] if owner_first["turn_response"] else None,
                "protocol_errors": group_errors,
            },
        )
    )

    latest_turn = owner_first["turn_response"]
    if latest_turn["payload"]["clarification"] is not None:
        member_followup = session.post(
            f"/api/conversations/{conversation_id}/turn",
            _group_turn_payload(
                text="friends",
                actor_user_id="user_friend",
                ui_action="answer_clarification",
                pending_question_id=latest_turn["payload"]["clarification"]["question_id"],
                active_task_id=owner_first["conversation"]["active_task_id"],
                plan_version=latest_turn["state_summary"]["plan_version"],
            ),
        )
    else:
        member_followup = session.post(
            f"/api/conversations/{conversation_id}/turn",
            _group_turn_payload(
                text="@AI 小王六点半后才有空，别太远",
                actor_user_id="user_friend",
                ui_action="submit_text",
                is_ai_mentioned=True,
                active_task_id=owner_first["conversation"]["active_task_id"],
                plan_version=latest_turn["state_summary"]["plan_version"],
            ),
        )
    results.append(
        _ok(
            "group_shared_task_chain",
            member_followup["ai_triggered"] is True
            and member_followup["conversation"]["active_task_id"] == owner_first["conversation"]["active_task_id"],
            {
                "active_task_id": member_followup["conversation"]["active_task_id"],
                "latest_action": member_followup["conversation"]["latest_turn"]["next_ui_action"],
            },
        )
    )

    blocked_confirm = session.post(
        f"/api/conversations/{conversation_id}/turn",
        _group_turn_payload(
            text="confirm_execution",
            actor_user_id="user_friend",
            ui_action="confirm_plan",
            active_task_id=member_followup["conversation"]["active_task_id"],
            plan_version=member_followup["turn_response"]["state_summary"]["plan_version"],
        ),
    )
    results.append(
        _ok(
            "group_non_owner_cannot_confirm",
            blocked_confirm["turn_response"] is None and bool(blocked_confirm["error_message"]),
            {"error_message": blocked_confirm["error_message"]},
        )
    )

    owner_confirm = session.post(
        f"/api/conversations/{conversation_id}/turn",
        _group_turn_payload(
            text="confirm_execution",
            actor_user_id="user_owner",
            ui_action="confirm_plan",
            active_task_id=member_followup["conversation"]["active_task_id"],
            plan_version=member_followup["turn_response"]["state_summary"]["plan_version"],
        ),
    )
    results.append(
        _ok(
            "group_owner_can_confirm",
            owner_confirm["turn_response"] is not None,
            {
                "next_ui_action": owner_confirm["turn_response"]["next_ui_action"] if owner_confirm["turn_response"] else None,
                "execution_status": owner_confirm["turn_response"]["state_summary"]["execution_status"] if owner_confirm["turn_response"] else None,
            },
        )
    )

    forbidden_payment = None
    try:
        session.post(
            f"/api/conversations/{conversation_id}/payment",
            {
                "actor_user_id": "user_friend",
                "mode": "split_bill",
                "total_amount": 300,
                "selected_user_ids": ["user_friend"],
            },
        )
    except urllib.error.HTTPError as exc:
        forbidden_payment = exc.code
    results.append(
        _ok(
            "group_non_owner_cannot_create_payment",
            forbidden_payment == 403,
            {"status_code": forbidden_payment},
        )
    )

    session.post(
        f"/api/conversations/{conversation_id}/invite",
        {"user_id": "user_guest", "display_name": "小李"},
    )
    split_payment = session.post(
        f"/api/conversations/{conversation_id}/payment",
        {
            "actor_user_id": "user_owner",
            "mode": "split_bill",
            "total_amount": 300,
            "selected_user_ids": ["user_owner", "user_guest"],
        },
    )
    payment_errors = _validate_model(PaymentSplitResponse, split_payment)
    results.append(
        _ok(
            "payment_split_subset",
            not payment_errors
            and split_payment["payment"]["selected_user_ids"] == ["user_owner", "user_guest"]
            and {item["user_id"] for item in split_payment["payment"]["participants"]} == {"user_owner", "user_guest"},
            {
                "selected_user_ids": split_payment["payment"]["selected_user_ids"],
                "participants": split_payment["payment"]["participants"],
                "protocol_errors": payment_errors,
            },
        )
    )

    owner_pays = session.post(
        f"/api/conversations/{conversation_id}/payment",
        {
            "actor_user_id": "user_owner",
            "mode": "owner_pays",
            "total_amount": 300,
            "selected_user_ids": ["user_owner", "user_friend", "user_guest"],
        },
    )
    results.append(
        _ok(
            "payment_owner_pays_mode",
            owner_pays["payment"]["selected_user_ids"] == ["user_owner"],
            {
                "selected_user_ids": owner_pays["payment"]["selected_user_ids"],
                "participants": owner_pays["payment"]["participants"],
                "payment_expires_at": owner_pays["payment"]["payment_expires_at"],
            },
        )
    )

    return {"ok": all(item["ok"] for item in results), "checks": results}


def _run_restart_recovery_check() -> dict[str, Any]:
    create_code = """
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path('backend').resolve()))
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
conversation = client.post('/api/conversations', json={'owner_user_id':'user_owner','owner_name':'我','title':'restart-check'}).json()
print(json.dumps({'conversation_id': conversation['conversation_id']}, ensure_ascii=False))
"""
    check_code = """
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path('backend').resolve()))
from app.state_store import state_store
conversation = state_store.get_conversation(sys.argv[1])
print(json.dumps({'exists_after_restart': conversation is not None}, ensure_ascii=False))
"""

    created = subprocess.run(
        [PYTHON_EXE, "-c", create_code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
        errors="replace",
    )
    if created.returncode != 0:
        return {"ok": False, "details": {"stderr": created.stderr, "stdout": created.stdout}}
    conversation_id = json.loads(created.stdout.strip().splitlines()[-1])["conversation_id"]

    checked = subprocess.run(
        [PYTHON_EXE, "-c", check_code, conversation_id],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
        errors="replace",
    )
    if checked.returncode != 0:
        return {"ok": False, "details": {"stderr": checked.stderr, "stdout": checked.stdout}}
    payload = json.loads(checked.stdout.strip().splitlines()[-1])
    return {
        "ok": payload["exists_after_restart"] is True,
        "details": payload | {"expected": "conversation should survive restart"},
    }


def run() -> int:
    started_at = time.time()
    root_session = LiveApiSession(BASE_URL)

    health = root_session.get("/api/health")
    llm_health = root_session.get("/api/health/llm")

    health_errors = _validate_model(HealthResponse, health)
    llm_health_errors = _validate_model(LLMHealthResponse, llm_health)

    degraded = {
        mode: _isolated_resilience_run(mode)
        for mode in ("missing_key", "wrong_endpoint", "timeout")
    }
    route_summary, route_details = _run_route_regression()
    single_user = _run_single_user_flow()
    execution = _run_execution_recovery()
    group_and_payment = _run_group_collaboration_and_payment()
    restart_recovery = _run_restart_recovery_check()

    report = {
        "base_url": BASE_URL,
        "duration_seconds": round(time.time() - started_at, 2),
        "health": _ok(
            "health",
            not health_errors
            and health["status"] == "ok"
            and health["llm_enabled"] is True
            and health["llm_provider"] == "qwen"
            and bool(health["llm_model"]),
            {"body": health, "validation_errors": health_errors},
        ),
        "llm_health": _ok(
            "llm_health",
            not llm_health_errors
            and llm_health["enabled"] is True
            and llm_health["reachable"] is True
            and llm_health["latency_ms"] is not None
            and llm_health["error"] is None,
            {"body": llm_health, "validation_errors": llm_health_errors},
        ),
        "degraded_modes": degraded,
        "route_regression_summary": route_summary,
        "route_regression_details": route_details,
        "single_user_flow": single_user,
        "execution_recovery": execution,
        "group_and_payment": group_and_payment,
        "restart_recovery": restart_recovery,
    }

    report["success"] = all(
        [
            report["health"]["ok"],
            report["llm_health"]["ok"],
            all(item["ok"] for item in degraded.values()),
            route_summary["overall_ok"],
            single_user["ok"],
            execution["ok"],
            group_and_payment["ok"],
            restart_recovery["ok"],
        ]
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(run())
