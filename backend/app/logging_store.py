from __future__ import annotations

from threading import Lock

from app.schemas import ReplayLogEntry


class InMemoryLoggingStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._entries_by_session: dict[str, list[ReplayLogEntry]] = {}

    def append(self, entry: ReplayLogEntry) -> None:
        with self._lock:
            self._entries_by_session.setdefault(entry.session_id, []).append(entry)

    def get_session_logs(self, session_id: str) -> list[ReplayLogEntry]:
        with self._lock:
            return list(self._entries_by_session.get(session_id, []))

    def reset(self) -> None:
        with self._lock:
            self._entries_by_session.clear()


logging_store = InMemoryLoggingStore()
