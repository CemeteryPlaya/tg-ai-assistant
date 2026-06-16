"""Per-user conversation history storage (in-memory for MVP)."""

from __future__ import annotations

from typing import Protocol

from pydantic_ai.messages import ModelMessage


class SessionStore(Protocol):
    def get(self, user_id: int) -> list[ModelMessage]: ...
    def set(self, user_id: int, messages: list[ModelMessage]) -> None: ...


class InMemorySessions:
    """Keeps the last ``max_messages`` messages per user in process memory."""

    def __init__(self, max_messages: int = 40) -> None:
        self._store: dict[int, list[ModelMessage]] = {}
        self._max = max_messages

    def get(self, user_id: int) -> list[ModelMessage]:
        return self._store.get(user_id, [])

    def set(self, user_id: int, messages: list[ModelMessage]) -> None:
        self._store[user_id] = list(messages)[-self._max :]
