from pathlib import Path

from unittest.mock import AsyncMock

from pydantic_ai.models.test import TestModel

from openclaw.bot import ERROR, find_item, handle_start, handle_text, menu_keyboard
from openclaw.onboarding import Onboarding
from tests.factories import FakeBot, FakeMessage, FakeState, make_config, make_services, make_user


def test_menu_keyboard_has_one_button_per_item():
    cfg = make_config(menu=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}])
    kb = menu_keyboard(cfg.ui.menu)
    assert len(kb.inline_keyboard) == 2
    assert kb.inline_keyboard[0][0].callback_data == "menu:a"


def test_find_item_returns_match_or_none():
    cfg = make_config(menu=[{"id": "a", "label": "A"}])
    assert find_item(cfg, "a").label == "A"
    assert find_item(cfg, "missing") is None


async def test_start_greets_active_user(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.upsert_active(1)
    m = FakeMessage("/start", make_user(1), FakeBot())
    await handle_start(m, svc, FakeState())
    assert m.answers[0].text == svc.cfg.ui.greeting
    assert m.answers[0].reply_markup is not None


async def test_start_unknown_prompts_name(tmp_path: Path):
    svc = make_services(tmp_path)
    m = FakeMessage("/start", make_user(2), FakeBot())
    state = FakeState()
    await handle_start(m, svc, state)
    assert "ФИО" in m.answers[-1].text
    assert await state.get_state() is Onboarding.awaiting_full_name


async def test_text_active_runs_agent_and_archives(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.upsert_active(1, full_name="Иван")
    m = FakeMessage("вопрос", make_user(1), FakeBot())
    with svc.agent.override(model=TestModel()):
        await handle_text(m, svc, FakeState())
    assert m.answers  # got a reply
    lines = (tmp_path / "chats" / "1.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2  # in + out


async def test_text_error_replies_and_skips_archive(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.upsert_active(1)
    svc.agent = AsyncMock()
    svc.agent.run = AsyncMock(side_effect=RuntimeError("boom"))
    m = FakeMessage("вопрос", make_user(1), FakeBot())
    await handle_text(m, svc, FakeState())
    assert m.answers[-1].text == ERROR
    assert not (tmp_path / "chats" / "1.jsonl").exists()


async def test_text_ignores_message_without_user(tmp_path: Path):
    svc = make_services(tmp_path)
    m = FakeMessage("привет", make_user(1), FakeBot())
    m.from_user = None
    await handle_text(m, svc, FakeState())
    assert m.answers == []
