from __future__ import annotations

from time import sleep

from fastapi.testclient import TestClient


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


def _post_turn(client: TestClient, payload: dict, cookies=None):
    if cookies:
        client.cookies.update(dict(cookies))
    response = client.post("/api/turn", json=payload)
    assert response.status_code == 200
    return response


def _start_planned_task(
    client: TestClient,
    initial_text: str = "today plan",
    clarification_answer: str = "friends",
    clarification_answers: dict[str, str] | None = None,
):
    first = _post_turn(
        client,
        {
            "text": initial_text,
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    first_body = first.json()
    if first_body["payload"]["clarification"] is None:
        return first, first_body, first, first_body

    answers = {**DEFAULT_CLARIFICATION_ANSWERS, **(clarification_answers or {})}
    answers["audience_preference"] = clarification_answer

    current_response = first
    current_body = first_body
    while current_body["payload"]["clarification"] is not None:
        question_id = current_body["payload"]["clarification"]["question_id"]
        answer = answers[question_id]
        current_response = _post_turn(
            client,
            {
                "text": answer,
                "ui_action": "answer_clarification",
                "active_task_id": current_body["state_summary"]["active_task_id"],
                "plan_version": current_body["state_summary"]["plan_version"],
                "pending_question_id": question_id,
            },
            current_response.cookies,
        )
        current_body = current_response.json()
    return first, first_body, current_response, current_body


def _confirm_plan(client: TestClient, plan_body: dict, cookies) -> dict:
    response = _post_turn(
        client,
        {
            "text": "confirm_execution",
            "ui_action": "confirm_plan",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        cookies,
    )
    return response.json()


def test_turn_api_and_session_continuity(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    first = _post_turn(
        client,
        {
            "text": "今天下午想出去玩",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    first_body = first.json()
    assert first_body["assistant_message"]
    assert "state_summary" in first_body
    assert "next_ui_action" in first_body
    assert "payload" in first_body
    assert "events" in first_body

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
    assert first_body["state_summary"]["session_id"] == second_body["state_summary"]["session_id"]
    assert first_body["state_summary"]["active_task_id"] == second_body["state_summary"]["active_task_id"]


def test_clarification_flow(client: TestClient):
    response = _post_turn(
        client,
        {
            "text": "今天下午想出去玩几个小时，别太远",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    body = response.json()
    assert body["next_ui_action"] == "answer_clarification"
    clarification = body["payload"]["clarification"]
    assert clarification["question_id"]
    assert clarification["title"]
    assert clarification["prompt"]
    assert clarification["options"]


def test_first_plan_requires_multiple_core_clarifications(client: TestClient):
    first = _post_turn(
        client,
        {
            "text": "这周想出去玩",
            "ui_action": "submit_text",
            "active_task_id": None,
            "plan_version": None,
            "pending_question_id": None,
        },
    )
    first_body = first.json()
    assert first_body["payload"]["clarification"]["question_id"] == "audience_preference"

    second = _post_turn(
        client,
        {
            "text": "friends",
            "ui_action": "answer_clarification",
            "active_task_id": first_body["state_summary"]["active_task_id"],
            "plan_version": first_body["state_summary"]["plan_version"],
            "pending_question_id": "audience_preference",
        },
        first.cookies,
    )
    second_body = second.json()
    assert second_body["next_ui_action"] == "answer_clarification"
    assert second_body["payload"]["main_plan"] is None
    assert second_body["payload"]["clarification"]["question_id"] == "party_size_preference"

    third = _post_turn(
        client,
        {
            "text": "6个人",
            "ui_action": "answer_clarification",
            "active_task_id": second_body["state_summary"]["active_task_id"],
            "plan_version": second_body["state_summary"]["plan_version"],
            "pending_question_id": "party_size_preference",
        },
        second.cookies,
    )
    third_body = third.json()
    assert third_body["payload"]["clarification"]["question_id"] == "duration_preference"

    fourth = _post_turn(
        client,
        {
            "text": "半天",
            "ui_action": "answer_clarification",
            "active_task_id": third_body["state_summary"]["active_task_id"],
            "plan_version": third_body["state_summary"]["plan_version"],
            "pending_question_id": "duration_preference",
        },
        third.cookies,
    )
    fourth_body = fourth.json()
    assert fourth_body["payload"]["clarification"]["question_id"] == "start_time_preference"

    fifth = _post_turn(
        client,
        {
            "text": "晚上七点",
            "ui_action": "answer_clarification",
            "active_task_id": fourth_body["state_summary"]["active_task_id"],
            "plan_version": fourth_body["state_summary"]["plan_version"],
            "pending_question_id": "start_time_preference",
        },
        fourth.cookies,
    )
    fifth_body = fifth.json()
    assert fifth_body["payload"]["clarification"]["question_id"] == "plan_focus_preference"

    sixth = _post_turn(
        client,
        {
            "text": "室内玩",
            "ui_action": "answer_clarification",
            "active_task_id": fifth_body["state_summary"]["active_task_id"],
            "plan_version": fifth_body["state_summary"]["plan_version"],
            "pending_question_id": "plan_focus_preference",
        },
        fifth.cookies,
    )
    sixth_body = sixth.json()
    assert sixth_body["payload"]["clarification"]["question_id"] == "budget_preference"

    seventh = _post_turn(
        client,
        {
            "text": "300左右",
            "ui_action": "answer_clarification",
            "active_task_id": sixth_body["state_summary"]["active_task_id"],
            "plan_version": sixth_body["state_summary"]["plan_version"],
            "pending_question_id": "budget_preference",
        },
        sixth.cookies,
    )
    seventh_body = seventh.json()
    assert seventh_body["payload"]["clarification"]["question_id"] == "indoor_preference"


def test_quick_plan_with_assumptions(client: TestClient):
    first = _post_turn(
        client,
        {
            "text": "今天想出去玩几个小时，别太远",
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
            "text": "skip",
            "ui_action": "answer_clarification",
            "active_task_id": first_body["state_summary"]["active_task_id"],
            "plan_version": first_body["state_summary"]["plan_version"],
            "pending_question_id": first_body["payload"]["clarification"]["question_id"],
        },
        first.cookies,
    )
    body = second.json()
    assert body["next_ui_action"] == "confirm_plan"
    assert body["payload"]["main_plan"]["title"]
    assert body["payload"]["assumptions"] == [
        "audience=friends",
        "start_time_preference=evening",
        "budget_band=mid",
        "indoor_preference=no_preference",
    ]


def test_different_constraints_produce_different_plans(client: TestClient):
    _, _, _, couple_plan = _start_planned_task(
        client,
        initial_text="today plan",
        clarification_answer="couple",
        clarification_answers={
            "party_size_preference": "2",
            "duration_preference": "short",
            "start_time_preference": "afternoon",
                "plan_focus_preference": "art_culture",
                "budget_preference": "mid_high",
                "indoor_preference": "indoor",
                "origin_preference": "西湖文化广场",
            },
    )
    client.cookies.clear()
    _, _, _, friends_plan = _start_planned_task(
        client,
        initial_text="today plan",
        clarification_answer="friends",
        clarification_answers={
            "party_size_preference": "6",
            "duration_preference": "night",
            "start_time_preference": "late_night",
                "plan_focus_preference": "indoor_play",
                "budget_preference": "mid",
                "indoor_preference": "no_preference",
                "origin_preference": "西湖文化广场",
            },
    )

    couple_main = couple_plan["payload"]["main_plan"]
    friends_main = friends_plan["payload"]["main_plan"]

    assert couple_main["source_bundle_id"] != friends_main["source_bundle_id"]
    assert couple_main["title"] != friends_main["title"]
    assert [stop["kind"] for stop in couple_main["stops"]] != [stop["kind"] for stop in friends_main["stops"]]


def test_plan_generation_and_chinese_explain_route(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="今天下午想带家人出去玩一下", clarification_answer="family")
    assert plan_body["payload"]["main_plan"]["title"]
    assert plan_body["payload"]["fallback_plan"]["title"]
    assert plan_body["state_summary"]["plan_version"] == "v1"

    explain = _post_turn(
        client,
        {
            "text": "为什么推荐这个？",
            "ui_action": "submit_text",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    explain_body = explain.json()
    assert explain_body["payload"]["route_type"] == "explain_request"
    assert explain_body["payload"]["explanation"]["main_reasons"]
    assert explain_body["state_summary"]["plan_version"] == "v1"


def test_planning_uses_extreme_mock_catalog(client: TestClient):
    _, _, _, plan_body = _start_planned_task(
        client,
        initial_text="今天下午想和朋友出去玩一下",
        clarification_answer="friends",
    )
    mock_results = plan_body["payload"]["mock_results"]
    main_plan = plan_body["payload"]["main_plan"]

    assert {"tour", "food", "travel", "entertainment", "shopping", "stay", "scenario_bundles"} <= set(mock_results.keys())
    assert main_plan["source_bundle_id"]
    assert main_plan["stops"][0]["entity_id"]
    assert main_plan["stops"][0]["source_domain"] in {"tour", "entertainment"}


def test_execute_success(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client)
    execute_body = _confirm_plan(client, plan_body, second.cookies)
    assert execute_body["next_ui_action"] == "show_result"
    assert execute_body["state_summary"]["execution_status"] == "committed"
    assert execute_body["payload"]["execution_result"]["order_id"]
    assert [item["step"] for item in execute_body["payload"]["execution_timeline"]] == [
        "pre_check",
        "hold",
        "commit",
    ]


def test_manual_confirm_on_ambiguous_confirm(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client)
    response = _post_turn(
        client,
        {
            "text": "先看看吧",
            "ui_action": "confirm_plan",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    body = response.json()
    assert body["next_ui_action"] == "manual_confirm"
    assert body["payload"]["clarification"]["question_id"] == "manual_confirmation_guard"


def test_execute_recovery_sold_out(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today sold_out plan")
    body = _confirm_plan(client, plan_body, second.cookies)
    assert body["next_ui_action"] == "choose_fallback"
    assert body["payload"]["recovery"]["action"] == "switch_fallback"
    assert body["payload"]["scenario_id"] == "sold_out"


def test_hold_fail_recovery(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today hold_fail plan")
    body = _confirm_plan(client, plan_body, second.cookies)
    assert body["next_ui_action"] == "choose_fallback"
    assert body["payload"]["recovery"]["failure_code"] == "HOLD_FAILED"


def test_full_chain_failure_compensates(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today full_chain_failure plan")
    body = _confirm_plan(client, plan_body, second.cookies)
    assert body["next_ui_action"] == "manual_confirm"
    assert body["payload"]["recovery"]["action"] == "compensate"
    assert any(item["step"] == "compensate" for item in body["payload"]["execution_timeline"])


def test_chaos_mode_pauses_after_uncertain_probes(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today plan chaos")
    body = _confirm_plan(client, plan_body, second.cookies)
    assert body["next_ui_action"] == "task_paused"
    assert body["payload"]["recovery"]["action"] == "task_pause"
    assert [item["step"] for item in body["payload"]["execution_timeline"]] == [
        "pre_check",
        "hold",
        "commit",
        "probe_status",
        "probe_status",
    ]


def test_partial_confirm_flow(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client)
    before_title = plan_body["payload"]["main_plan"]["title"]
    partial = _post_turn(
        client,
        {
            "text": "partial_change",
            "ui_action": "partial_confirm",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
            "partial_confirm": {
                "accepted_nodes": ["restaurant"],
                "rejected_nodes": ["activity"],
                "locked_subchains": ["restaurant"],
                "requested_change_scope": "activity_only",
            },
        },
        second.cookies,
    )
    body = partial.json()
    assert body["state_summary"]["plan_version"] == "v2"
    assert body["payload"]["requested_change_scope"] == "activity_only"
    assert body["payload"]["accepted_nodes"] == ["restaurant"]
    assert body["payload"]["locked_subchains"] == ["restaurant"]
    assert body["payload"]["main_plan"]["title"] != before_title


def test_hold_expiring_then_renew(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today timeout plan")
    execute = _confirm_plan(client, plan_body, second.cookies)
    assert execute["next_ui_action"] == "hold_expiring"

    resumed = _post_turn(
        client,
        {
            "text": "resume_execution",
            "ui_action": "resume_task",
            "active_task_id": execute["state_summary"]["active_task_id"],
            "plan_version": execute["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    resumed_body = resumed.json()
    steps = [item["step"] for item in resumed_body["payload"]["execution_timeline"]]
    assert "renew" in steps


def test_uncertain_commit_hard_stop(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today timeout plan")
    execute = _confirm_plan(client, plan_body, second.cookies)
    resumed = _post_turn(
        client,
        {
            "text": "resume_execution",
            "ui_action": "resume_task",
            "active_task_id": execute["state_summary"]["active_task_id"],
            "plan_version": execute["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    body = resumed.json()
    assert body["next_ui_action"] == "task_paused"
    assert body["state_summary"]["execution_status"] == "task_paused"
    assert body["state_summary"]["uncertain_count"] == 2


def test_plan_expired_not_committed_after_expiry(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today timeout plan")
    execute = _confirm_plan(client, plan_body, second.cookies)
    assert execute["next_ui_action"] == "hold_expiring"

    sleep(7)

    resumed = _post_turn(
        client,
        {
            "text": "resume_execution",
            "ui_action": "resume_task",
            "active_task_id": execute["state_summary"]["active_task_id"],
            "plan_version": execute["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    body = resumed.json()
    assert body["next_ui_action"] == "manual_confirm"
    assert body["payload"]["recovery"]["failure_code"] == "PLAN_EXPIRED_NOT_COMMITTED"
    assert any(item["step"] == "plan_expired_not_committed" for item in body["payload"]["execution_timeline"])


def test_new_task_split_from_existing_context(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client)
    new_task = _post_turn(
        client,
        {
            "text": "另外一个明天的约会方案",
            "ui_action": "submit_text",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    new_task_body = new_task.json()
    assert new_task_body["state_summary"]["active_task_id"] != plan_body["state_summary"]["active_task_id"]
    assert new_task_body["next_ui_action"] in {"answer_clarification", "confirm_plan"}


def test_chinese_patch_conflict_marks_state(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="今天下午想带家人出去玩一下", clarification_answer="family")
    changed = _post_turn(
        client,
        {
            "text": "改成朋友聚会",
            "ui_action": "submit_text",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    body = changed.json()
    assert body["next_ui_action"] == "answer_clarification"
    assert body["payload"]["route_type"] == "update_constraints"
    assert body["payload"]["conflict_flags"]

    logs = client.get(f"/api/logs/{body['state_summary']['session_id']}")
    latest = logs.json()[-1]
    assert latest["state_patch"]["constraint_changes"]
    assert latest["state_patch"]["conflict_flags"]


def test_resume_task_recovers_old_context(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client)
    paused = _post_turn(
        client,
        {
            "text": "先暂停",
            "ui_action": "submit_text",
            "active_task_id": plan_body["state_summary"]["active_task_id"],
            "plan_version": plan_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        second.cookies,
    )
    paused_body = paused.json()
    assert paused_body["next_ui_action"] == "task_paused"

    resumed = _post_turn(
        client,
        {
            "text": "resume_execution",
            "ui_action": "resume_task",
            "active_task_id": paused_body["state_summary"]["active_task_id"],
            "plan_version": paused_body["state_summary"]["plan_version"],
            "pending_question_id": None,
        },
        paused.cookies,
    )
    resumed_body = resumed.json()
    assert resumed_body["state_summary"]["active_task_id"] == paused_body["state_summary"]["active_task_id"]
    assert resumed_body["state_summary"]["plan_version"] == paused_body["state_summary"]["plan_version"]
    assert resumed_body["next_ui_action"] == "confirm_plan"


def test_log_replay_fields(client: TestClient):
    _, _, second, plan_body = _start_planned_task(client, initial_text="today plan chaos_compensate")
    execute = _confirm_plan(client, plan_body, second.cookies)
    session_id = execute["state_summary"]["session_id"]
    logs = client.get(f"/api/logs/{session_id}")
    assert logs.status_code == 200
    latest = logs.json()[-1]

    assert latest["session_id"] == session_id
    assert latest["full_state_snapshot"]
    assert latest["state_patch"]
    assert latest["router_decision"]
    assert latest["tool_input_output"]
    assert latest["final_outcome"]
    assert latest["scenario_id"]
    assert latest["scenario_step"] >= 0
    assert latest["recovery_branch"]["action"] == "compensate"
