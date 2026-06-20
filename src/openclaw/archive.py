"""File-based JSONL chat archive with agent-context reconstruction.

One file per user: ``<chats_dir>/<user_id>.jsonl``, one JSON object per message.
Replaces ``InMemorySessions`` as the agent's conversation-history source so context
survives process restarts and the archive stays human-readable on disk.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)


class ChatArchive:
    def __init__(self, chats_dir: str | Path, max_messages: int = 40) -> None:
        self._dir = Path(chats_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_messages

    def _path(self, user_id: int) -> Path:
        return self._dir / f"{user_id}.jsonl"

    def append(self, user_id: int, name: str, direction: str, text: str) -> None:
        """Append one message (``direction`` is ``"in"`` or ``"out"``)."""
        record = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "uid": user_id,
            "name": name,
            "dir": direction,
            "text": text,
        }
        with open(self._path(user_id), "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()

    def load_history(self, user_id: int) -> list[ModelMessage]:
        """Rebuild the last ``max_messages`` turns as Pydantic AI message history."""
        path = self._path(user_id)
        if not path.exists():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
        history: list[ModelMessage] = []
        for line in lines[-self._max :]:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            text = rec.get("text", "")
            if rec.get("dir") == "in":
                history.append(ModelRequest(parts=[UserPromptPart(content=text)]))
            else:
                history.append(ModelResponse(parts=[TextPart(content=text)]))
        return history
