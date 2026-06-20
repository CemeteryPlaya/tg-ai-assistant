from pathlib import Path

from openclaw import admin
from tests.factories import (
    FakeBot,
    FakeCallback,
    FakeMessage,
    FakeState,
    make_services,
    make_user,
)


def _datas(keyboard):
    return [b.callback_data for row in keyboard.inline_keyboard for b in row]


async def test_panel_hidden_for_employee(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.upsert_active(1)
    m = FakeMessage("/admin", make_user(1), FakeBot())
    await admin.open_panel(m, svc)
    assert "недоступна" in m.answers[-1].text
    assert m.answers[-1].reply_markup is None


async def test_panel_shown_for_admin_without_admins_button(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.add_by_admin(1, "Админ", 99)
    svc.users.set_role(1, "admin")
    m = FakeMessage("/admin", make_user(1), FakeBot())
    await admin.open_panel(m, svc)
    datas = _datas(m.answers[-1].reply_markup)
    assert {"adm:users", "adm:requests", "adm:add"} <= set(datas)
    assert "adm:admins" not in datas


async def test_panel_shows_admins_button_for_super(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={2})
    m = FakeMessage("/admin", make_user(2), FakeBot())
    await admin.open_panel(m, svc)
    assert "adm:admins" in _datas(m.answers[-1].reply_markup)


async def test_add_by_id_flow(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={2})
    state = FakeState()
    bot = FakeBot()
    start = FakeCallback("adm:add", make_user(2), FakeMessage("", make_user(2), bot), bot)
    await admin.on_add_start(start, svc, state)
    await admin.add_id_received(FakeMessage("777", make_user(2), bot), state, svc)
    await admin.add_name_received(FakeMessage("Новый Сотрудник", make_user(2), bot), state, svc)
    row = svc.users.get(777)
    assert row.status == "active"
    assert row.source == "admin"
    assert row.full_name == "Новый Сотрудник"


async def test_promote_requires_super(tmp_path: Path):
    # appointed admin cannot promote
    svc = make_services(tmp_path)
    svc.users.add_by_admin(3, "Адм", 99)
    svc.users.set_role(3, "admin")
    svc.users.upsert_active(5)
    bot = FakeBot()
    cb = FakeCallback("act:promote:5", make_user(3), FakeMessage("", make_user(3), bot), bot)
    await admin.on_action(cb, svc)
    assert svc.users.get(5).role == "employee"

    # super can promote
    svc2 = make_services(tmp_path, env_admin_ids={2})
    svc2.users.upsert_active(5)
    cb2 = FakeCallback("act:promote:5", make_user(2), FakeMessage("", make_user(2), bot), bot)
    await admin.on_action(cb2, svc2)
    assert svc2.users.get(5).role == "admin"


async def test_demote_admin(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={2})
    svc.users.add_by_admin(3, "Адм", 99)
    svc.users.set_role(3, "admin")
    bot = FakeBot()
    cb = FakeCallback("act:demote:3", make_user(2), FakeMessage("", make_user(2), bot), bot)
    await admin.on_action(cb, svc)
    assert svc.users.get(3).role == "employee"


async def test_revoke_blocks_env_super(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={2, 8})
    bot = FakeBot()
    cb = FakeCallback("act:revoke:8", make_user(2), FakeMessage("", make_user(2), bot), bot)
    await admin.on_action(cb, svc)
    row = svc.users.get(8)
    assert row is None or row.status != "denied"


async def test_panel_callback_opens_for_super(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={2})
    bot = FakeBot()
    msg = FakeMessage("", make_user(2), bot)
    cb = FakeCallback("adm:panel", make_user(2), msg, bot)
    await admin.show_panel(cb, svc)
    assert msg.answers[-1].reply_markup is not None


async def test_panel_callback_denied_for_employee(tmp_path: Path):
    svc = make_services(tmp_path)
    svc.users.upsert_active(7)
    bot = FakeBot()
    msg = FakeMessage("", make_user(7), bot)
    cb = FakeCallback("adm:panel", make_user(7), msg, bot)
    await admin.show_panel(cb, svc)
    assert msg.answers == []
    assert cb.answers and cb.answers[-1].show_alert


async def test_revoke_employee(tmp_path: Path):
    svc = make_services(tmp_path, env_admin_ids={2})
    svc.users.upsert_active(5)
    bot = FakeBot()
    cb = FakeCallback("act:revoke:5", make_user(2), FakeMessage("", make_user(2), bot), bot)
    await admin.on_action(cb, svc)
    assert svc.users.get(5).status == "denied"
