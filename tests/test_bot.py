from unittest.mock import AsyncMock, MagicMock

from openclaw.bot import (
    DENIED,
    ERROR,
    allowed,
    find_item,
    handle_menu,
    handle_start,
    handle_text,
    menu_keyboard,
)
from tests.factories import make_config


def make_message(text: str = "привет", user_id: int = 1, chat_id: int = 10):
    m = AsyncMock()  # m.answer is an awaitable AsyncMock
    m.text = text
    m.from_user = MagicMock(id=user_id)
    m.chat = MagicMock(id=chat_id)
    m.bot = AsyncMock()  # m.bot.send_chat_action is awaitable
    return m


def test_allowed_open_when_whitelist_empty():
    cfg = make_config(allowed_users=[])
    assert allowed(cfg, 999) is True


def test_allowed_respects_whitelist():
    cfg = make_config(allowed_users=[111])
    assert allowed(cfg, 111) is True
    assert allowed(cfg, 999) is False


def test_menu_keyboard_has_one_button_per_item():
    cfg = make_config(menu=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}])
    kb = menu_keyboard(cfg.ui.menu)
    assert len(kb.inline_keyboard) == 2
    assert kb.inline_keyboard[0][0].callback_data == "menu:a"


async def test_start_denies_unlisted_user():
    cfg = make_config(allowed_users=[111])
    m = make_message(user_id=999)
    await handle_start(m, cfg)
    m.answer.assert_awaited_once_with(DENIED)


async def test_start_shows_greeting_and_menu():
    cfg = make_config(allowed_users=[])
    m = make_message(user_id=1)
    await handle_start(m, cfg)
    args, kwargs = m.answer.call_args
    assert args[0] == cfg.ui.greeting
    assert kwargs["reply_markup"] is not None


async def test_menu_returns_seed_prompt():
    cfg = make_config()
    c = AsyncMock()
    c.data = "menu:leave_request"
    c.message = AsyncMock()
    await handle_menu(c, cfg)
    c.message.answer.assert_awaited_once()
    assert "Заявка на отпуск" in c.message.answer.call_args.args[0]
    c.answer.assert_awaited_once()


async def test_text_denies_unlisted_user():
    cfg = make_config(allowed_users=[111])
    m = make_message(user_id=999)
    await handle_text(m, cfg, agent=AsyncMock(), sessions=MagicMock())
    m.answer.assert_awaited_once_with(DENIED)


async def test_text_runs_agent_persists_and_replies():
    cfg = make_config(allowed_users=[])
    m = make_message(text="вопрос", user_id=1)

    result = MagicMock()
    result.output = "ответ"
    result.all_messages.return_value = ["m1", "m2"]

    agent = MagicMock()
    agent.run = AsyncMock(return_value=result)

    sessions = MagicMock()
    sessions.get.return_value = []

    await handle_text(m, cfg, agent, sessions)

    agent.run.assert_awaited_once()
    sessions.set.assert_called_once_with(1, ["m1", "m2"])
    m.answer.assert_awaited_with("ответ")


async def test_text_replies_error_when_agent_raises():
    cfg = make_config(allowed_users=[])
    m = make_message(text="вопрос", user_id=1)

    agent = MagicMock()
    agent.run = AsyncMock(side_effect=RuntimeError("boom"))

    sessions = MagicMock()
    sessions.get.return_value = []

    await handle_text(m, cfg, agent, sessions)

    m.answer.assert_awaited_once_with(ERROR)
    sessions.set.assert_not_called()  # history must not be persisted on failure


def test_find_item_returns_match_or_none():
    cfg = make_config(menu=[{"id": "a", "label": "A"}])
    assert find_item(cfg, "a").label == "A"
    assert find_item(cfg, "missing") is None


async def test_menu_unknown_id_uses_fallback_label():
    cfg = make_config(menu=[{"id": "a", "label": "A"}])
    c = AsyncMock()
    c.data = "menu:does_not_exist"
    c.message = AsyncMock()
    await handle_menu(c, cfg)
    assert "задача" in c.message.answer.call_args.args[0]
    c.answer.assert_awaited_once()


async def test_start_ignores_message_without_user():
    cfg = make_config(allowed_users=[])
    m = make_message(user_id=1)
    m.from_user = None  # channel post / anonymous admin
    await handle_start(m, cfg)
    m.answer.assert_not_awaited()


async def test_menu_handles_missing_message():
    cfg = make_config()
    c = AsyncMock()
    c.data = "menu:leave_request"
    c.message = None  # original message too old
    await handle_menu(c, cfg)  # must not raise
    c.answer.assert_awaited_once()
