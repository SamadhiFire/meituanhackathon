from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient


DEFAULT_GROUP_CLARIFICATION_ANSWERS = {
    "audience_preference": "friends",
    "party_size_preference": "4",
    "duration_preference": "half_day",
    "start_time_preference": "evening",
    "plan_focus_preference": "indoor_play",
    "budget_preference": "mid",
    "indoor_preference": "no_preference",
    "origin_preference": "西湖文化广场",
}


def _create_conversation(client: TestClient) -> dict:
    response = client.post(
        "/api/conversations",
        json={"owner_user_id": "user_owner", "owner_name": "我", "title": "周末局"},
    )
    assert response.status_code == 200
    return response.json()


def _invite(client: TestClient, conversation_id: str, user_id: str, display_name: str) -> dict:
    response = client.post(
        f"/api/conversations/{conversation_id}/invite",
        json={"user_id": user_id, "display_name": display_name},
    )
    assert response.status_code == 200
    return response.json()


def _group_turn(client: TestClient, conversation_id: str, payload: dict) -> dict:
    response = client.post(f"/api/conversations/{conversation_id}/turn", json=payload)
    assert response.status_code == 200
    return response.json()


def _drive_group_plan(
    client: TestClient,
    conversation_id: str,
    *,
    actor_user_id: str,
    initial_text: str,
    overrides: dict[str, str] | None = None,
) -> dict:
    answers = {**DEFAULT_GROUP_CLARIFICATION_ANSWERS, **(overrides or {})}
    body = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": actor_user_id,
            "text": initial_text,
            "is_ai_mentioned": True,
            "ui_action": "submit_text",
        },
    )
    while body["turn_response"] and body["turn_response"]["payload"]["clarification"] is not None:
        question = body["turn_response"]["payload"]["clarification"]
        question_id = question["question_id"]
        answer = answers[question_id]
        body = _group_turn(
            client,
            conversation_id,
            {
                "actor_user_id": actor_user_id,
                "text": answer,
                "is_ai_mentioned": True,
                "ui_action": "answer_clarification",
                "pending_question_id": question_id,
                "active_task_id": body["conversation"]["active_task_id"],
                "plan_version": body["turn_response"]["state_summary"]["plan_version"],
            },
        )
    return body


def test_conversation_starts_with_ai_and_owner_only(client: TestClient):
    conversation = _create_conversation(client)

    assert conversation["title"] == "周末局"
    assert conversation["owner_user_id"] == "user_owner"
    assert len(conversation["members"]) == 2
    assert [member["role"] for member in conversation["members"]] == ["ai", "owner"]
    assert conversation["active_task_id"] is None


def test_invite_member_and_non_ai_message_does_not_trigger_agent(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]
    _invite(client, conversation_id, "user_friend", "小王")

    body = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": "user_friend",
            "text": "我六点以后才有空",
            "is_ai_mentioned": False,
            "ui_action": "submit_text",
        },
    )

    assert body["ai_triggered"] is False
    assert body["turn_response"] is None
    assert body["conversation"]["messages"][-1]["actor_user_id"] == "user_friend"


def test_group_turn_reuses_existing_planning_chain(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]

    first = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": "user_owner",
            "text": "@小团 今天下午想出去玩",
            "is_ai_mentioned": True,
            "ui_action": "submit_text",
        },
    )
    assert first["ai_triggered"] is True
    assert first["turn_response"]["next_ui_action"] == "answer_clarification"
    assert first["turn_response"]["payload"]["clarification"]["question_id"] == "audience_preference"

    second = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": "user_owner",
            "text": "friends",
            "is_ai_mentioned": True,
            "ui_action": "answer_clarification",
            "pending_question_id": "audience_preference",
            "active_task_id": first["conversation"]["active_task_id"],
            "plan_version": first["turn_response"]["state_summary"]["plan_version"],
        },
    )
    assert second["turn_response"]["next_ui_action"] == "answer_clarification"
    assert second["turn_response"]["payload"]["clarification"]["question_id"] == "party_size_preference"

    planned = _drive_group_plan(
        client,
        conversation_id,
        actor_user_id="user_owner",
        initial_text="@小团 今天下午想出去玩",
    )
    assert planned["turn_response"]["payload"]["main_plan"] is not None
    assert planned["conversation"]["latest_turn"]["state_summary"]["active_task_id"] == planned["conversation"]["active_task_id"]
    assert planned["conversation"]["messages"][-1]["actor_user_id"] == "ai_assistant"


def test_single_user_group_turn_treats_first_message_as_new_task(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]

    first = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": "user_owner",
            "text": "我要吃饭",
            "is_ai_mentioned": True,
            "ui_action": "submit_text",
        },
    )

    assert first["ai_triggered"] is True
    assert first["turn_response"]["payload"]["route_type"] == "new_task"
    assert first["turn_response"]["next_ui_action"] == "answer_clarification"
    assert first["turn_response"]["payload"]["clarification"]["question_id"] == "audience_preference"
    assert first["conversation"]["active_task_id"] == first["turn_response"]["state_summary"]["active_task_id"]


def test_new_conversation_does_not_inherit_previous_task_round(client: TestClient):
    first_conversation = _create_conversation(client)
    first_planned = _drive_group_plan(
        client,
        first_conversation["conversation_id"],
        actor_user_id="user_owner",
        initial_text="@小团 今天下午想出去玩",
    )
    assert first_planned["turn_response"]["state_summary"]["plan_version"] == "v1"

    changed = _group_turn(
        client,
        first_conversation["conversation_id"],
        {
            "actor_user_id": "user_owner",
            "text": "我不喜欢这些地方，换一版",
            "is_ai_mentioned": True,
            "ui_action": "submit_text",
            "active_task_id": first_planned["conversation"]["active_task_id"],
            "plan_version": first_planned["turn_response"]["state_summary"]["plan_version"],
        },
    )
    assert changed["turn_response"]["state_summary"]["plan_version"] == "v2"

    second_conversation = _create_conversation(client)
    cold_start = _group_turn(
        client,
        second_conversation["conversation_id"],
        {
            "actor_user_id": "user_owner",
            "text": "我要吃饭",
            "is_ai_mentioned": True,
            "ui_action": "submit_text",
            "active_task_id": changed["conversation"]["active_task_id"],
            "plan_version": changed["turn_response"]["state_summary"]["plan_version"],
        },
    )

    assert cold_start["turn_response"]["payload"]["route_type"] == "new_task"
    assert cold_start["turn_response"]["state_summary"]["plan_version"] != changed["turn_response"]["state_summary"]["plan_version"]
    assert cold_start["conversation"]["active_task_id"] != changed["conversation"]["active_task_id"]


def test_only_owner_can_confirm_group_execution(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]
    _invite(client, conversation_id, "user_friend", "小王")

    planned = _drive_group_plan(
        client,
        conversation_id,
        actor_user_id="user_owner",
        initial_text="@小团 今天晚上和朋友吃饭再逛逛",
    )

    blocked = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": "user_friend",
            "text": "confirm_execution",
            "is_ai_mentioned": True,
            "ui_action": "confirm_plan",
            "active_task_id": planned["conversation"]["active_task_id"],
            "plan_version": planned["turn_response"]["state_summary"]["plan_version"],
        },
    )
    assert blocked["turn_response"] is None
    assert "发起人确认" in blocked["error_message"]

    confirmed = _group_turn(
        client,
        conversation_id,
        {
            "actor_user_id": "user_owner",
            "text": "confirm_execution",
            "is_ai_mentioned": True,
            "ui_action": "confirm_plan",
            "active_task_id": planned["conversation"]["active_task_id"],
            "plan_version": planned["turn_response"]["state_summary"]["plan_version"],
        },
    )
    assert confirmed["turn_response"]["next_ui_action"] in {
        "show_result",
        "hold_expiring",
        "choose_fallback",
        "manual_confirm",
        "task_paused",
    }
    assert "confirm_execution" not in [
        message["content"]
        for message in confirmed["conversation"]["messages"]
        if message["actor_user_id"] == "user_owner"
    ]


def test_payment_split_can_target_subset_and_expires_after_seven_days(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]
    _invite(client, conversation_id, "user_friend", "小王")
    _invite(client, conversation_id, "user_guest", "小李")

    response = client.post(
        f"/api/conversations/{conversation_id}/payment",
        json={
            "actor_user_id": "user_owner",
            "mode": "split_bill",
            "total_amount": 300,
            "selected_user_ids": ["user_owner", "user_guest"],
        },
    )
    assert response.status_code == 200
    payment = response.json()["payment"]

    assert payment["mode"] == "split_bill"
    assert payment["selected_user_ids"] == ["user_owner", "user_guest"]
    assert {item["user_id"] for item in payment["participants"]} == {"user_owner", "user_guest"}
    assert "user_friend" not in payment["selected_user_ids"]

    created_at = datetime.fromisoformat(payment["created_at"])
    expires_at = datetime.fromisoformat(payment["payment_expires_at"])
    assert 6.9 < (expires_at - created_at).total_seconds() / 86400 < 7.1


def test_split_bill_requires_at_least_two_payers(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]

    response = client.post(
        f"/api/conversations/{conversation_id}/payment",
        json={
            "actor_user_id": "user_owner",
            "mode": "split_bill",
            "total_amount": 300,
            "selected_user_ids": ["user_owner"],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "split_bill_requires_at_least_two_payers"


def test_confirm_with_payment_binds_plan_and_is_idempotent(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]
    _invite(client, conversation_id, "user_friend", "小王")
    planned = _drive_group_plan(
        client,
        conversation_id,
        actor_user_id="user_owner",
        initial_text="@小团 今天晚上和朋友吃饭再逛逛",
    )
    plan = planned["turn_response"]["payload"]["main_plan"]
    plan_version = planned["turn_response"]["state_summary"]["plan_version"]

    payload = {
        "actor_user_id": "user_owner",
        "mode": "split_bill",
        "total_amount": plan["estimated_total_cost"],
        "selected_user_ids": ["user_owner", "user_friend"],
        "plan_id": plan["plan_id"],
        "plan_version": plan_version,
        "idempotency_key": f"{conversation_id}:{plan['plan_id']}:{plan_version}",
    }
    first = client.post(f"/api/conversations/{conversation_id}/confirm-with-payment", json=payload)
    second = client.post(f"/api/conversations/{conversation_id}/confirm-with-payment", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    first_payment = first.json()["payment"]
    second_payment = second.json()["payment"]
    assert first_payment["payment_id"] == second_payment["payment_id"]
    assert first_payment["plan_id"] == plan["plan_id"]
    assert first_payment["plan_version"] == plan_version


def test_confirm_with_payment_rejects_stale_plan_version(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]
    planned = _drive_group_plan(
        client,
        conversation_id,
        actor_user_id="user_owner",
        initial_text="@小团 今天晚上和朋友吃饭再逛逛",
    )
    plan = planned["turn_response"]["payload"]["main_plan"]

    response = client.post(
        f"/api/conversations/{conversation_id}/confirm-with-payment",
        json={
            "actor_user_id": "user_owner",
            "mode": "owner_pays",
            "total_amount": plan["estimated_total_cost"],
            "selected_user_ids": ["user_owner"],
            "plan_id": plan["plan_id"],
            "plan_version": "v0",
            "idempotency_key": "stale-confirm",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "stale_plan_version"
    assert client.get(f"/api/conversations/{conversation_id}").json()["payment"] is None


def test_owner_pays_does_not_force_all_members_to_split(client: TestClient):
    conversation = _create_conversation(client)
    conversation_id = conversation["conversation_id"]
    _invite(client, conversation_id, "user_friend", "小王")

    response = client.post(
        f"/api/conversations/{conversation_id}/payment",
        json={
            "actor_user_id": "user_owner",
            "mode": "owner_pays",
            "total_amount": 300,
            "selected_user_ids": ["user_owner", "user_friend"],
        },
    )
    assert response.status_code == 200
    payment = response.json()["payment"]

    assert payment["mode"] == "owner_pays"
    assert payment["selected_user_ids"] == ["user_owner"]
    assert [item["user_id"] for item in payment["participants"]] == ["user_owner"]

    forbidden = client.post(
        f"/api/conversations/{conversation_id}/payment",
        json={
            "actor_user_id": "user_friend",
            "mode": "split_bill",
            "total_amount": 300,
            "selected_user_ids": ["user_friend"],
        },
    )
    assert forbidden.status_code == 403
