from __future__ import annotations

from app.llm_runtime import LLMProbeResult, llm_runtime
from app.scheduler import build_clarification_question, extract_constraints_patch
from app.schemas import (
    Audience,
    BudgetBand,
    ConstraintExtractionResult,
    DurationPreference,
    IndoorPreference,
    PlanExplanation,
    PlanFocus,
    RouteDecision,
    RouteType,
    StartTimePreference,
    TaskConstraints,
)


DEFAULT_CLARIFICATION_ANSWERS = {
    "audience_preference": "friends",
    "party_size_preference": "4",
    "duration_preference": "half_day",
    "start_time_preference": "evening",
    "plan_focus_preference": "indoor_play",
    "budget_preference": "mid",
    "indoor_preference": "no_preference",
    "origin_preference": "西湖文化广场",
}


def test_free_text_clarifications_parse_start_time_budget_and_indoor_without_llm():
    start_time = extract_constraints_patch(
        "\u665a\u4e0a\u4e03\u70b9\u5f00\u59cb",
        pending_question_id="start_time_preference",
        current_constraints=TaskConstraints(),
        enable_llm=False,
    )
    assert start_time.patch.start_time_preference == StartTimePreference.EVENING
    assert start_time.recognized_fields == ["start_time_preference"]

    budget = extract_constraints_patch(
        "\u9884\u7b97300\u5de6\u53f3",
        pending_question_id="budget_preference",
        current_constraints=TaskConstraints(),
        enable_llm=False,
    )
    assert budget.patch.budget_band == BudgetBand.MID
    assert budget.recognized_fields == ["budget_band"]

    indoor = extract_constraints_patch(
        "\u5c3d\u91cf\u5ba4\u5185",
        pending_question_id="indoor_preference",
        current_constraints=TaskConstraints(),
        enable_llm=False,
    )
    assert indoor.patch.indoor_preference == IndoorPreference.INDOOR
    assert indoor.recognized_fields == ["indoor_preference"]


def test_party_size_requires_exact_count_without_llm():
    fuzzy = extract_constraints_patch(
        "4-5人",
        pending_question_id="party_size_preference",
        current_constraints=TaskConstraints(),
        enable_llm=False,
    )
    assert fuzzy.patch.party_size is None
    assert "party_size" not in fuzzy.recognized_fields

    exact = extract_constraints_patch(
        "我和3个朋友",
        pending_question_id="party_size_preference",
        current_constraints=TaskConstraints(),
        enable_llm=False,
    )
    assert exact.patch.party_size == 4
    assert exact.recognized_fields == ["party_size"]


def test_party_size_range_overrides_llm_guess(monkeypatch):
    monkeypatch.setattr(
        llm_runtime,
        "extract_constraints",
        lambda text, pending_question_id=None, current_constraints=None: ConstraintExtractionResult(
            patch=TaskConstraints(party_size=4),
            recognized_fields=["party_size"],
        ),
    )

    result = extract_constraints_patch(
        "这个周末 4-5 个人出去",
        pending_question_id=None,
        current_constraints=TaskConstraints(),
        enable_llm=True,
    )

    assert result.patch.party_size is None
    assert "party_size" not in result.recognized_fields


def test_party_size_question_starts_from_two_and_guides_free_text():
    question = build_clarification_question("party_size_preference")

    assert [option["value"] for option in question.model_dump()["options"]] == ["2", "3", "4", "5"]
    assert "输入框回复准确人数" in question.prompt
    assert question.allow_skip is False


def _post_turn(client, payload: dict, cookies=None):
    if cookies:
        client.cookies.update(dict(cookies))
    response = client.post("/api/turn", json=payload)
    assert response.status_code == 200
    return response


def _start_planned_task(client, initial_text: str = "today plan", overrides: dict[str, str] | None = None):
    answers = {**DEFAULT_CLARIFICATION_ANSWERS, **(overrides or {})}
    current_response = _post_turn(
        client,
        {
            "text": initial_text,
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    current_body = current_response.json()

    while current_body["payload"]["clarification"] is not None:
        question_id = current_body["payload"]["clarification"]["question_id"]
        current_response = _post_turn(
            client,
            {
                "text": answers[question_id],
                "ui_action": "answer_clarification",
                "active_task_id": current_body["state_summary"]["active_task_id"],
                "plan_version": current_body["state_summary"]["plan_version"],
                "pending_question_id": question_id,
            },
            current_response.cookies,
        )
        current_body = current_response.json()

    return current_response, current_body


def test_llm_health_endpoint_uses_probe_result(client, monkeypatch):
    monkeypatch.setattr(
        llm_runtime,
        "probe",
        lambda: LLMProbeResult(
            enabled=True,
            provider="qwen",
            model="qwen-plus",
            endpoint="https://example.com/v1/chat/completions",
            reachable=True,
            latency_ms=321,
            sample="OK",
        ),
    )

    response = client.get("/api/health/llm")
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["provider"] == "qwen"
    assert body["reachable"] is True
    assert body["latency_ms"] == 321


def test_llm_extraction_can_resolve_fuzzy_first_turn(client, monkeypatch):
    monkeypatch.setattr(
        llm_runtime,
        "extract_constraints",
        lambda text, pending_question_id=None, current_constraints=None: ConstraintExtractionResult(
            patch=TaskConstraints(
                audience=Audience.FAMILY,
                budget_band=BudgetBand.LOW,
                indoor_preference=IndoorPreference.INDOOR,
            ),
            recognized_fields=["audience", "budget_band", "indoor_preference"],
        ),
    )

    response = _post_turn(
        client,
        {
            "text": "不想太折腾，别太贵，带家里人，室内点更安心",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    body = response.json()
    assert body["next_ui_action"] == "answer_clarification"
    assert body["payload"]["main_plan"] is None
    assert body["payload"]["clarification"]["question_id"] == "party_size_preference"


def test_llm_extraction_can_jump_to_plan_when_all_core_constraints_are_present(client, monkeypatch):
    monkeypatch.setattr(
        llm_runtime,
        "extract_constraints",
        lambda text, pending_question_id=None, current_constraints=None: ConstraintExtractionResult(
            patch=TaskConstraints(
                audience=Audience.COUPLE,
                party_size=2,
                duration_preference=DurationPreference.NIGHT,
                start_time_preference=StartTimePreference.EVENING,
                plan_focus=PlanFocus.EAT_CHAT,
                budget_band=BudgetBand.MID_HIGH,
                indoor_preference=IndoorPreference.INDOOR,
            ),
            recognized_fields=[
                "audience",
                "party_size",
                "duration_preference",
                "start_time_preference",
                "plan_focus",
                "budget_band",
                "indoor_preference",
            ],
        ),
    )

    response = _post_turn(
        client,
        {
            "text": "今晚两个人约会，想吃点好的再找个室内轻松聊聊天的地方",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    body = response.json()
    assert body["next_ui_action"] == "answer_clarification"
    assert body["payload"]["clarification"]["question_id"] == "origin_preference"
    assert body["payload"]["assumptions"] == []


def test_llm_router_can_split_new_task_from_ambiguous_followup(client, monkeypatch):
    second, plan_body = _start_planned_task(client)
    original_task_id = plan_body["state_summary"]["active_task_id"]

    monkeypatch.setattr(
        llm_runtime,
        "classify_route",
        lambda **kwargs: RouteDecision(
            route_type=RouteType.NEW_TASK,
            confidence=0.91,
            reason="llm_router: user started a separate request",
        ),
    )

    response = _post_turn(
        client,
        {
            "text": "顺便再整一套纪念日晚饭",
            "ui_action": "submit_text",
            "active_task_id": original_task_id,
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    body = response.json()
    assert body["state_summary"]["active_task_id"] != original_task_id
    assert body["payload"]["route_type"] == "new_task"


def test_llm_explanation_can_override_default_reasoning(client, monkeypatch):
    _, plan_body = _start_planned_task(client)

    monkeypatch.setattr(
        llm_runtime,
        "build_explanation",
        lambda task_state: PlanExplanation(
            main_reasons=["更适合同伴偏好", "路线更顺", "预算更稳"],
            fallback_tradeoffs=["备选距离更远"],
        ),
    )

    response = _post_turn(
        client,
        {
            "text": "为什么推荐这个",
            "ui_action": "submit_text",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
    )
    body = response.json()
    assert body["payload"]["route_type"] == "explain_request"
    assert body["payload"]["explanation"]["main_reasons"][0] == "更适合同伴偏好"
