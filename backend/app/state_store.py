from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.config import STATE_STORE_PATH, STATE_STORE_SQLITE_PATH
from app.schemas import (
    ConversationMember,
    ConversationState,
    ExecutionState,
    GroupMessage,
    ParticipantRole,
    PaymentMode,
    PaymentSplitParticipant,
    PaymentSplitState,
    PaymentStatus,
    SessionState,
    StateSummary,
    TaskState,
)


class PersistentStateStore:
    def __init__(self, storage_path: Path | str | None = None) -> None:
        self._lock = RLock()
        self._storage_path = Path(storage_path or _default_storage_path())
        self._legacy_json_path = STATE_STORE_PATH
        self._allow_legacy_import = storage_path is None
        self._storage_existed_before_init = self._storage_path.exists()
        self._sessions: dict[str, SessionState] = {}
        self._tasks: dict[str, TaskState] = {}
        self._executions: dict[str, ExecutionState] = {}
        self._conversations: dict[str, ConversationState] = {}
        self._load_from_disk()

    def get_or_create_session(self, session_id: str | None = None) -> SessionState:
        with self._lock:
            resolved_session_id = session_id or f"sess_{uuid4().hex[:12]}"
            session = self._sessions.get(resolved_session_id)
            if session is None:
                default_task_id = f"task_{uuid4().hex[:12]}"
                session = SessionState(
                    session_id=resolved_session_id,
                    active_task_id=default_task_id,
                )
                self._sessions[resolved_session_id] = session
                self._persist()
            return session

    def get_or_create_task(self, task_id: str | None = None) -> TaskState:
        with self._lock:
            resolved_task_id = task_id or f"task_{uuid4().hex[:12]}"
            task = self._tasks.get(resolved_task_id)
            if task is None:
                task = TaskState(task_id=resolved_task_id)
                self._tasks[resolved_task_id] = task
                self._persist()
            return task

    def create_task(self) -> TaskState:
        return self.get_or_create_task()

    def get_or_create_execution(self, task_id: str) -> ExecutionState:
        with self._lock:
            execution = self._executions.get(task_id)
            if execution is None:
                execution = ExecutionState(task_id=task_id)
                self._executions[task_id] = execution
                self._persist()
            return execution

    def save_session(self, session: SessionState) -> None:
        with self._lock:
            self._sessions[session.session_id] = session
            self._persist()

    def save_task(self, task: TaskState) -> None:
        with self._lock:
            self._tasks[task.task_id] = task
            self._persist()

    def save_execution(self, execution: ExecutionState) -> None:
        with self._lock:
            self._executions[execution.task_id] = execution
            self._persist()

    def create_conversation(
        self,
        owner_user_id: str = "user_owner",
        owner_name: str = "我",
        title: str | None = None,
    ) -> ConversationState:
        with self._lock:
            now = _now_iso()
            conversation_id = f"conv_{uuid4().hex[:12]}"
            owner = ConversationMember(
                user_id=owner_user_id,
                display_name=owner_name,
                role=ParticipantRole.OWNER,
                is_ai=False,
                joined_at=now,
            )
            ai_member = ConversationMember(
                user_id="ai_assistant",
                display_name="小团",
                role=ParticipantRole.AI,
                is_ai=True,
                joined_at=now,
            )
            conversation = ConversationState(
                conversation_id=conversation_id,
                title=title or f"新会话 {len(self._conversations) + 1}",
                owner_user_id=owner_user_id,
                active_task_id=None,
                members=[ai_member, owner],
                messages=[],
                created_at=now,
                updated_at=now,
            )
            self._conversations[conversation_id] = conversation
            self._persist()
            return conversation

    def list_conversations(self) -> list[ConversationState]:
        with self._lock:
            updated = False
            for conversation in self._conversations.values():
                updated = self._refresh_payment_expiry(conversation) or updated
            if updated:
                self._persist()
            return sorted(
                self._conversations.values(),
                key=lambda item: item.updated_at,
                reverse=True,
            )

    def get_conversation(self, conversation_id: str) -> ConversationState | None:
        with self._lock:
            conversation = self._conversations.get(conversation_id)
            if conversation is not None and self._refresh_payment_expiry(conversation):
                self._persist()
            return conversation

    def save_conversation(self, conversation: ConversationState) -> None:
        with self._lock:
            conversation.updated_at = _now_iso()
            self._refresh_payment_expiry(conversation)
            self._conversations[conversation.conversation_id] = conversation
            self._persist()

    def invite_member(
        self,
        conversation_id: str,
        display_name: str,
        user_id: str | None = None,
    ) -> ConversationState | None:
        with self._lock:
            conversation = self._conversations.get(conversation_id)
            if conversation is None:
                return None

            resolved_user_id = user_id or f"user_{uuid4().hex[:8]}"
            if not any(member.user_id == resolved_user_id for member in conversation.members):
                conversation.members.append(
                    ConversationMember(
                        user_id=resolved_user_id,
                        display_name=display_name,
                        role=ParticipantRole.MEMBER,
                        is_ai=False,
                        joined_at=_now_iso(),
                    )
                )
            self.save_conversation(conversation)
            return conversation

    def append_group_message(
        self,
        conversation: ConversationState,
        actor_user_id: str,
        content: str,
        is_ai_mentioned: bool = False,
    ) -> GroupMessage:
        with self._lock:
            member = self.find_conversation_member(conversation, actor_user_id)
            message = GroupMessage(
                message_id=f"msg_{uuid4().hex[:12]}",
                conversation_id=conversation.conversation_id,
                actor_user_id=actor_user_id,
                actor_name=member.display_name if member else actor_user_id,
                content=content,
                is_ai_mentioned=is_ai_mentioned,
                created_at=_now_iso(),
            )
            conversation.messages.append(message)
            self.save_conversation(conversation)
            return message

    def find_conversation_member(
        self,
        conversation: ConversationState,
        user_id: str,
    ) -> ConversationMember | None:
        return next((member for member in conversation.members if member.user_id == user_id), None)

    def create_payment_split(
        self,
        conversation: ConversationState,
        mode: PaymentMode,
        total_amount: float,
        selected_user_ids: list[str],
        plan_id: str | None = None,
        plan_version: str | None = None,
        idempotency_key: str | None = None,
    ) -> PaymentSplitState:
        with self._lock:
            if (
                idempotency_key
                and conversation.payment is not None
                and conversation.payment.idempotency_key == idempotency_key
            ):
                return conversation.payment

            non_ai_members = [member for member in conversation.members if not member.is_ai]
            if mode == PaymentMode.OWNER_PAYS:
                payer_ids = [conversation.owner_user_id]
            else:
                valid_ids = {member.user_id for member in non_ai_members}
                payer_ids = [user_id for user_id in selected_user_ids if user_id in valid_ids]
                if len(payer_ids) < 2:
                    raise ValueError("split_bill_requires_at_least_two_payers")

            amount = round(total_amount / len(payer_ids), 2)
            participants = []
            for user_id in payer_ids:
                member = self.find_conversation_member(conversation, user_id)
                if member is None:
                    continue
                participants.append(
                    PaymentSplitParticipant(
                        user_id=member.user_id,
                        display_name=member.display_name,
                        amount=amount,
                    )
                )

            now = datetime.now(UTC)
            payment = PaymentSplitState(
                payment_id=f"pay_{uuid4().hex[:12]}",
                conversation_id=conversation.conversation_id,
                mode=mode,
                total_amount=total_amount,
                plan_id=plan_id,
                plan_version=plan_version,
                idempotency_key=idempotency_key,
                selected_user_ids=payer_ids,
                participants=participants,
                status=PaymentStatus.PENDING,
                created_at=now.isoformat(),
                payment_expires_at=(now + timedelta(days=7)).isoformat(),
            )
            conversation.payment = payment
            self.save_conversation(conversation)
            return payment

    def reset(self) -> None:
        with self._lock:
            self._sessions.clear()
            self._tasks.clear()
            self._executions.clear()
            self._conversations.clear()
            self._persist()

    def build_state_summary(
        self,
        session: SessionState,
        task: TaskState,
        execution: ExecutionState,
    ) -> StateSummary:
        return StateSummary(
            session_id=session.session_id,
            active_task_id=session.active_task_id,
            plan_version=task.plan_version,
            router_confidence=session.router_confidence,
            replan_count=task.replan_count,
            execution_status=execution.execution_status,
            expires_at=execution.expires_at,
            renew_count=execution.renew_count,
            uncertain_count=execution.uncertain_count,
            pause_reason=execution.pause_reason,
            chaos_mode=task.chaos_mode,
        )

    def _refresh_payment_expiry(self, conversation: ConversationState) -> bool:
        if conversation.payment is None:
            return False
        if conversation.payment.status != PaymentStatus.PENDING:
            return False

        expires_at = datetime.fromisoformat(conversation.payment.payment_expires_at)
        if expires_at <= datetime.now(UTC):
            conversation.payment.status = PaymentStatus.EXPIRED
            return True
        return False

    def _load_from_disk(self) -> None:
        with self._lock:
            self._storage_path.parent.mkdir(parents=True, exist_ok=True)
            if self._storage_path.exists() and self._storage_path.suffix.lower() == ".json":
                try:
                    payload = json.loads(self._storage_path.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                    payload = None
                if payload is not None:
                    self._hydrate_from_payload(payload)
                    return
            self._init_sqlite()
            if not self._storage_path.exists():
                return
            if self._load_from_sqlite():
                return
            if self._allow_legacy_import:
                legacy_payload = self._read_legacy_json_payload()
                if legacy_payload is not None:
                    self._hydrate_from_payload(legacy_payload)
                    self._persist()

    def _init_sqlite(self) -> None:
        with sqlite3.connect(self._storage_path) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA busy_timeout=5000")
            for table_name in ("sessions", "tasks", "executions", "conversations"):
                connection.execute(
                    f"""
                    CREATE TABLE IF NOT EXISTS {table_name} (
                        id TEXT PRIMARY KEY,
                        payload TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )

    def _load_from_sqlite(self) -> bool:
        try:
            with sqlite3.connect(self._storage_path) as connection:
                connection.row_factory = sqlite3.Row
                sessions = connection.execute("SELECT id, payload FROM sessions").fetchall()
                tasks = connection.execute("SELECT id, payload FROM tasks").fetchall()
                executions = connection.execute("SELECT id, payload FROM executions").fetchall()
                conversations = connection.execute("SELECT id, payload FROM conversations").fetchall()
        except sqlite3.DatabaseError:
            return False

        if not any((sessions, tasks, executions, conversations)):
            if self._allow_legacy_import and not self._storage_existed_before_init:
                legacy_payload = self._read_legacy_json_payload()
                if legacy_payload is not None:
                    self._hydrate_from_payload(legacy_payload)
                    self._persist()
                    return True
            try:
                maybe_json = json.loads(self._storage_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                return True
            self._hydrate_from_payload(maybe_json)
            self._persist()
            return True

        self._sessions = {
            row["id"]: SessionState.model_validate(json.loads(row["payload"]))
            for row in sessions
        }
        self._tasks = {
            row["id"]: TaskState.model_validate(json.loads(row["payload"]))
            for row in tasks
        }
        self._executions = {
            row["id"]: ExecutionState.model_validate(json.loads(row["payload"]))
            for row in executions
        }
        self._conversations = {
            row["id"]: ConversationState.model_validate(json.loads(row["payload"]))
            for row in conversations
        }
        return True

    def _read_legacy_json_payload(self) -> dict | None:
        candidates = []
        if self._storage_path.suffix.lower() == ".json":
            candidates.append(self._storage_path)
        candidates.append(self._legacy_json_path)

        for path in dict.fromkeys(candidates):
            if not path.exists():
                continue
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                continue
        return None

    def _hydrate_from_payload(self, payload: dict) -> None:
        self._sessions = {
            session_id: SessionState.model_validate(session_payload)
            for session_id, session_payload in (payload.get("sessions") or {}).items()
        }
        self._tasks = {
            task_id: TaskState.model_validate(task_payload)
            for task_id, task_payload in (payload.get("tasks") or {}).items()
        }
        self._executions = {
            task_id: ExecutionState.model_validate(execution_payload)
            for task_id, execution_payload in (payload.get("executions") or {}).items()
        }
        self._conversations = {
            conversation_id: ConversationState.model_validate(conversation_payload)
            for conversation_id, conversation_payload in (payload.get("conversations") or {}).items()
        }

    def _persist(self) -> None:
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_sqlite()
        now = _now_iso()
        with sqlite3.connect(self._storage_path) as connection:
            connection.execute("PRAGMA busy_timeout=5000")
            self._replace_table(
                connection,
                "sessions",
                {
                    session_id: session.model_dump(mode="json")
                    for session_id, session in self._sessions.items()
                },
                now,
            )
            self._replace_table(
                connection,
                "tasks",
                {
                    task_id: task.model_dump(mode="json")
                    for task_id, task in self._tasks.items()
                },
                now,
            )
            self._replace_table(
                connection,
                "executions",
                {
                    task_id: execution.model_dump(mode="json")
                    for task_id, execution in self._executions.items()
                },
                now,
            )
            self._replace_table(
                connection,
                "conversations",
                {
                    conversation_id: conversation.model_dump(mode="json")
                    for conversation_id, conversation in self._conversations.items()
                },
                now,
            )

    def _replace_table(
        self,
        connection: sqlite3.Connection,
        table_name: str,
        rows: dict[str, dict],
        updated_at: str,
    ) -> None:
        connection.execute(f"DELETE FROM {table_name}")
        connection.executemany(
            f"INSERT INTO {table_name} (id, payload, updated_at) VALUES (?, ?, ?)",
            [
                (row_id, json.dumps(payload, ensure_ascii=False), updated_at)
                for row_id, payload in rows.items()
            ],
        )


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _default_storage_path() -> Path:
    if "pytest" in sys.modules:
        return Path(tempfile.gettempdir()) / f"meituan_ai_state_store_test_{os.getpid()}.sqlite3"
    return STATE_STORE_SQLITE_PATH


state_store = PersistentStateStore()
