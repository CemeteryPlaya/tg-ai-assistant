import json
from pathlib import Path

from pydantic_ai.messages import ModelRequest, ModelResponse

from openclaw.archive import ChatArchive


def test_append_writes_jsonl(tmp_path: Path):
    arc = ChatArchive(tmp_path)
    arc.append(1, "Иван", "in", "привет")
    lines = (tmp_path / "1.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["dir"] == "in"
    assert rec["text"] == "привет"
    assert rec["uid"] == 1
    assert rec["name"] == "Иван"
    assert "ts" in rec


def test_load_history_reconstructs(tmp_path: Path):
    arc = ChatArchive(tmp_path)
    arc.append(1, "Иван", "in", "вопрос1")
    arc.append(1, "бот", "out", "ответ1")
    arc.append(1, "Иван", "in", "вопрос2")
    history = arc.load_history(1)
    assert len(history) == 3
    assert isinstance(history[0], ModelRequest)
    assert isinstance(history[1], ModelResponse)
    assert isinstance(history[2], ModelRequest)


def test_load_history_truncates(tmp_path: Path):
    arc = ChatArchive(tmp_path, max_messages=2)
    for i in range(4):
        arc.append(1, "Иван", "in", f"m{i}")
    history = arc.load_history(1)
    assert len(history) == 2


def test_load_history_missing_file(tmp_path: Path):
    assert ChatArchive(tmp_path).load_history(999) == []


def test_restart_reads_existing(tmp_path: Path):
    ChatArchive(tmp_path).append(1, "Иван", "in", "до рестарта")
    # A fresh instance (simulating process restart) must see prior records.
    history = ChatArchive(tmp_path).load_history(1)
    assert len(history) == 1
    assert isinstance(history[0], ModelRequest)
