from pathlib import Path

from unittest.mock import AsyncMock

from pydantic_ai.models.test import TestModel

from openclaw.access import Role
from openclaw.bot import ERROR, find_item, handle_start, handle_text, start_keyboard
from openclaw.onboarding import Onboarding
from tests.factories import FakeBot, FakeMessage, FakeState, make_config, make_services, make_user


def _datas(kb):
    return [b.callback_data for row in kb.inline_keyboard for b in row]


def test_start_keyboard_menu_items_for_employee():
    cfg = make_config(menu=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}])
    kb = start_keyboard(cfg, Role.EMPLOYEE)
    assert _datas(kb) == ["menu:a", "menu:b"]  # no admin button


def test_start_keyboard_adds_admin_button_for_admin():
    cfg = make_config(menu=[{"id": "a", "label": "A"}])
    assert "adm:panel" in _datas(start_keyboard(cfg, Role.SUPER_ADMIN))


def test_start_keyboard_none_when_empty_for_employee():
    cfg = make_config()
    cfg.ui.menu.clear()
    assert start_keyboard(cfg, Role.EMPLOYEE) is None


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


async def test_start_shows_admin_button_for_admin(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={1})  # super-admin
    m = FakeMessage("/start", make_user(1), FakeBot())
    await handle_start(m, svc, FakeState())
    datas = [b.callback_data for row in m.answers[0].reply_markup.inline_keyboard for b in row]
    assert "adm:panel" in datas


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
