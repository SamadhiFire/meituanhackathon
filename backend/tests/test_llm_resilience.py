from __future__ import annotations

from app.llm_runtime import llm_runtime


def _post_turn(client, payload: dict, cookies=None):
    if cookies:
        client.cookies.update(dict(cookies))
    response = client.post("/api/turn", json=payload)
    assert response.status_code == 200
    return response


def _raise_runtime_error(message: str):
    def _raiser(**kwargs):
        raise RuntimeError(message)

    return _raiser


def test_missing_api_key_reports_gracefully_and_turn_still_works(client, monkeypatch):
    monkeypatch.setenv("ALLOW_LIVE_LLM_IN_TESTS", "true")
    monkeypatch.setattr("app.llm_runtime.resolve_llm_api_key", lambda: None)

    health = client.get("/api/health/llm")
    assert health.status_code == 200
    health_body = health.json()
    assert health_body["enabled"] is False
    assert health_body["reachable"] is None
    assert health_body["error"] == "missing_api_key"

    turn = _post_turn(
        client,
        {
            "text": "今天下班后想和朋友一起吃饭再逛逛",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    turn_body = turn.json()
    assert turn_body["next_ui_action"] in {"answer_clarification", "confirm_plan"}
    assert turn_body["assistant_message"]
    assert turn_body["payload"]["route_type"] == "new_task"


def test_broken_llm_endpoint_marks_probe_unreachable_without_breaking_turn(client, monkeypatch):
    monkeypatch.setenv("ALLOW_LIVE_LLM_IN_TESTS", "true")
    monkeypatch.setattr("app.llm_runtime.resolve_llm_api_key", lambda: "test-key")
    monkeypatch.setattr(
        llm_runtime,
        "_chat",
        _raise_runtime_error("network_error: connection refused"),
    )

    health = client.get("/api/health/llm")
    assert health.status_code == 200
    health_body = health.json()
    assert health_body["enabled"] is True
    assert health_body["reachable"] is False
    assert "network_error" in health_body["error"]

    turn = _post_turn(
        client,
        {
            "text": "预算 300，最好室内",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    turn_body = turn.json()
    assert turn_body["assistant_message"]
    assert turn_body["next_ui_action"] == "answer_clarification"


def test_timeout_during_explanation_falls_back_to_default_reasoning(client, monkeypatch):
    first = _post_turn(
        client,
        {
            "text": "today plan",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    first_body = first.json()
    second = _post_turn(
        client,
        {
            "text": "friends",
            "ui_action": "answer_clarification",
            "active_task_id": first_body["state_summary"]["active_task_id"],
            "plan_version": first_body["state_summary"]["plan_version"],
            "pending_question_id": first_body["payload"]["clarification"]["question_id"],
        },
        first.cookies,
    )
    second_body = second.json()

    monkeypatch.setenv("ALLOW_LIVE_LLM_IN_TESTS", "true")
    monkeypatch.setattr("app.llm_runtime.resolve_llm_api_key", lambda: "test-key")
    monkeypatch.setattr(
        llm_runtime,
        "_chat",
        _raise_runtime_error("network_error: timed out"),
    )

    explain = _post_turn(
        client,
        {
            "text": "为什么推荐这一版",
            "ui_action": "submit_text",
            "active_task_id": second_body["state_summary"]["active_task_id"],
            "plan_version": second_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    explain_body = explain.json()
    assert explain_body["payload"]["route_type"] == "explain_request"
    assert explain_body["payload"]["explanation"]["main_reasons"]
    assert explain_body["state_summary"]["plan_version"] == second_body["state_summary"]["plan_version"]
