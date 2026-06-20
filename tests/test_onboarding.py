from pathlib import Path

from openclaw import onboarding
from openclaw.bot import handle_text
from openclaw.onboarding import Onboarding
from tests.factories import (
    FakeBot,
    FakeCallback,
    FakeMessage,
    FakeState,
    make_services,
    make_user,
)


async def test_unknown_user_prompted_for_name(tmp_path: Path):
    svc = make_services(tmp_path)
    bot = FakeBot()
    m = FakeMessage("привет", make_user(5), bot)
    state = FakeState()
    await handle_text(m, svc, state)
    assert "ФИО" in m.answers[-1].text
    assert await state.get_state() is Onboarding.awaiting_full_name


async def test_name_creates_request_and_shows_id(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={999})
    bot = FakeBot()
    m = FakeMessage("Иван Иванов", make_user(5, username="ivan", first_name="Иван"), bot)
    state = FakeState()
    await onboarding.receive_full_name(m, state, svc)

    row = svc.users.get(5)
    assert row is not None and row.status == "pending" and row.full_name == "Иван Иванов"
    assert "5" in m.answers[-1].text  # own id shown to the applicant
    # admin 999 was notified with approve/deny buttons
    notif = [s for s in bot.sent if s.chat_id == 999]
    assert notif
    assert notif[0].reply_markup.inline_keyboard[0][0].callback_data == "req:approve:5"


async def test_pending_user_gets_waiting_message(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.create_request(5, "Иван", "ivan", "Иван")
    m = FakeMessage("ещё вопрос", make_user(5), FakeBot())
    await handle_text(m, svc, FakeState())
    assert "рассмотрении" in m.answers[-1].text
    assert not (tmp_path / "chats" / "5.jsonl").exists()  # agent not invoked


async def test_secret_promotes_super(tmp_path: Path):
    svc = make_services(tmp_path, admin_secret="open-sesame")
    bot = FakeBot()
    m = FakeMessage("open-sesame", make_user(5), bot, message_id=42)
    await handle_text(m, svc, FakeState())
    assert svc.users.get(5).role == "super_admin"
    assert (m.chat.id, 42) in bot.deleted


async def test_approve_callback_activates(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={999})
    svc.users.create_request(5, "Иван", "ivan", "Иван")
    bot = FakeBot()
    cb = FakeCallback("req:approve:5", make_user(999), FakeMessage("", make_user(999), bot), bot)
    await onboarding.handle_decision(cb, svc)
    assert svc.users.get(5).status == "active"


async def test_deny_callback_denies(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={999})
    svc.users.create_request(5, "Иван", "ivan", "Иван")
    bot = FakeBot()
    cb = FakeCallback("req:deny:5", make_user(999), FakeMessage("", make_user(999), bot), bot)
    await onboarding.handle_decision(cb, svc)
    assert svc.users.get(5).status == "denied"


async def test_non_admin_cannot_approve(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.upsert_active(7)  # plain employee
    svc.users.create_request(5, "Иван", "ivan", "Иван")
    bot = FakeBot()
    cb = FakeCallback("req:approve:5", make_user(7), FakeMessage("", make_user(7), bot), bot)
    await onboarding.handle_decision(cb, svc)
    assert svc.users.get(5).status == "pending"  # unchanged
