from __future__ import annotations

from pathlib import Path

from app.state_store import PersistentStateStore


def test_state_store_persists_conversation_and_runtime_state(tmp_path: Path):
    storage_path = tmp_path / "state-store.json"
    first_store = PersistentStateStore(storage_path=storage_path)

    session = first_store.get_or_create_session("sess_demo")
    task = first_store.get_or_create_task(session.active_task_id)
    execution = first_store.get_or_create_execution(task.task_id)
    conversation = first_store.create_conversation(
        owner_user_id="user_owner",
        owner_name="我",
        title="持久化验收",
    )

    task.constraints_summary = "audience=friends"
    execution.execution_status = "planned"
    conversation.active_task_id = task.task_id

    first_store.save_session(session)
    first_store.save_task(task)
    first_store.save_execution(execution)
    first_store.save_conversation(conversation)

    second_store = PersistentStateStore(storage_path=storage_path)
    restored_session = second_store.get_or_create_session("sess_demo")
    restored_task = second_store.get_or_create_task(task.task_id)
    restored_execution = second_store.get_or_create_execution(task.task_id)
    restored_conversation = second_store.get_conversation(conversation.conversation_id)

    assert restored_session.session_id == "sess_demo"
    assert restored_task.constraints_summary == "audience=friends"
    assert restored_execution.execution_status == "planned"
    assert restored_conversation is not None
    assert restored_conversation.title == "持久化验收"


def test_reset_clears_persisted_state(tmp_path: Path):
    storage_path = tmp_path / "state-store.json"
    store = PersistentStateStore(storage_path=storage_path)
    store.create_conversation(title="待清理")
    assert storage_path.exists()

    store.reset()

    reloaded = PersistentStateStore(storage_path=storage_path)
    assert reloaded.list_conversations() == []
