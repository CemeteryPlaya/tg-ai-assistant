"""Inline /admin panel: user management and role administration."""

from __future__ import annotations

from aiogram import Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from .access import Role, can_manage_access, can_manage_admins, resolve_role
from .services import Services

NOT_ADMIN = "Команда недоступна."
NO_RIGHTS = "Недостаточно прав."
BAD_ID = "Не похоже на числовой ID. Отмена."


class AdminFSM(StatesGroup):
    awaiting_add_id = State()
    awaiting_add_name = State()


def _role(svc: Services, user_id: int) -> Role:
    return resolve_role(svc.users.get(user_id), user_id, svc.env_admin_ids)


def panel_keyboard(role: Role) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="👥 Сотрудники", callback_data="adm:users")],
        [InlineKeyboardButton(text="📥 Заявки", callback_data="adm:requests")],
        [InlineKeyboardButton(text="➕ Добавить по ID", callback_data="adm:add")],
    ]
    if can_manage_admins(role):
        rows.append([InlineKeyboardButton(text="🛡 Админы", callback_data="adm:admins")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _user_label(row) -> str:
    tag = f"@{row.username}" if row.username else (row.tg_name or "—")
    return f"{row.full_name or '—'} · {tag} · {row.telegram_id} · {row.role}"


async def open_panel(message: Message, svc: Services) -> None:
    if message.from_user is None:
        return
    role = _role(svc, message.from_user.id)
    if not can_manage_access(role):
        await message.answer(NOT_ADMIN)
        return
    await message.answer("Админ-панель:", reply_markup=panel_keyboard(role))


async def show_panel(callback: CallbackQuery, svc: Services) -> None:
    """Open the panel from the inline 'Админ' button in the greeting."""
    role = _role(svc, callback.from_user.id)
    if not can_manage_access(role):
        await callback.answer(NOT_ADMIN, show_alert=True)
        return
    if callback.message is not None:
        await callback.message.answer("Админ-панель:", reply_markup=panel_keyboard(role))
    await callback.answer()


async def _guard(callback: CallbackQuery, svc: Services, *, need_super: bool) -> Role | None:
    role = _role(svc, callback.from_user.id)
    ok = can_manage_admins(role) if need_super else can_manage_access(role)
    if not ok:
        await callback.answer(NO_RIGHTS, show_alert=True)
        return None
    return role


def _list_keyboard(rows, prefix: str) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=_user_label(r), callback_data=f"{prefix}:{r.telegram_id}")]
        for r in rows
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons or [])


async def on_users(callback: CallbackQuery, svc: Services) -> None:
    if await _guard(callback, svc, need_super=False) is None:
        return
    rows = [r for r in svc.users.list_all() if r.status == "active"]
    text = "Активные пользователи:" if rows else "Активных пользователей нет."
    if callback.message is not None:
        await callback.message.answer(text, reply_markup=_list_keyboard(rows, "usr"))
    await callback.answer()


async def on_requests(callback: CallbackQuery, svc: Services) -> None:
    if await _guard(callback, svc, need_super=False) is None:
        return
    rows = svc.users.list_by_status("pending")
    if callback.message is not None:
        if not rows:
            await callback.message.answer("Заявок нет.")
        for r in rows:
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="✅ Подтвердить", callback_data=f"req:approve:{r.telegram_id}"
                        ),
                        InlineKeyboardButton(
                            text="❌ Отклонить", callback_data=f"req:deny:{r.telegram_id}"
                        ),
                    ]
                ]
            )
            await callback.message.answer(_user_label(r), reply_markup=kb)
    await callback.answer()


async def on_admins(callback: CallbackQuery, svc: Services) -> None:
    if await _guard(callback, svc, need_super=True) is None:
        return
    rows = svc.users.list_admins()
    buttons = [
        [InlineKeyboardButton(text=f"➖ {_user_label(r)}", callback_data=f"act:demote:{r.telegram_id}")]
        for r in rows
    ]
    if callback.message is not None:
        await callback.message.answer(
            "Админы (нажмите, чтобы снять). Назначить — в карточке сотрудника.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons or []),
        )
    await callback.answer()


async def on_user_detail(callback: CallbackQuery, svc: Services) -> None:
    role = await _guard(callback, svc, need_super=False)
    if role is None:
        return
    target_id = int((callback.data or "").split(":")[1])
    row = svc.users.get(target_id)
    if row is None:
        await callback.answer("Пользователь не найден.", show_alert=True)
        return
    buttons = [[InlineKeyboardButton(text="🚫 Отозвать доступ", callback_data=f"act:revoke:{target_id}")]]
    if can_manage_admins(role):
        if row.role == "admin":
            buttons.append([InlineKeyboardButton(text="➖ Снять админа", callback_data=f"act:demote:{target_id}")])
        elif row.role == "employee":
            buttons.append([InlineKeyboardButton(text="🛡 Сделать админом", callback_data=f"act:promote:{target_id}")])
    if callback.message is not None:
        await callback.message.answer(
            _user_label(row), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
        )
    await callback.answer()


async def on_action(callback: CallbackQuery, svc: Services) -> None:
    _, verb, raw_id = (callback.data or "").split(":")
    target_id = int(raw_id)
    need_super = verb in ("promote", "demote")
    role = await _guard(callback, svc, need_super=need_super)
    if role is None:
        return
    if verb == "revoke":
        if target_id in svc.env_admin_ids:
            await callback.answer("Нельзя отозвать главного администратора.", show_alert=True)
            return
        svc.users.set_status(target_id, "denied", decided_by=callback.from_user.id)
        done = "Доступ отозван."
    elif verb == "promote":
        svc.users.set_role(target_id, "admin")
        done = "Назначен админом."
    elif verb == "demote":
        if target_id in svc.env_admin_ids:
            await callback.answer("Нельзя снять главного администратора.", show_alert=True)
            return
        svc.users.set_role(target_id, "employee")
        done = "Роль снята."
    else:
        await callback.answer("Неизвестное действие.", show_alert=True)
        return
    if callback.message is not None:
        await callback.message.answer(f"{done} (id {target_id})")
    await callback.answer()


async def on_add_start(callback: CallbackQuery, svc: Services, state) -> None:
    if await _guard(callback, svc, need_super=False) is None:
        return
    await state.set_state(AdminFSM.awaiting_add_id)
    if callback.message is not None:
        await callback.message.answer("Отправьте Telegram ID сотрудника (число).")
    await callback.answer()


async def add_id_received(message: Message, state, svc: Services) -> None:
    raw = (message.text or "").strip()
    if not raw.lstrip("-").isdigit():
        await message.answer(BAD_ID)
        await state.clear()
        return
    await state.update_data(add_id=int(raw))
    await state.set_state(AdminFSM.awaiting_add_name)
    await message.answer("Теперь отправьте ФИО сотрудника.")


async def add_name_received(message: Message, state, svc: Services) -> None:
    data = await state.get_data()
    target_id = int(data["add_id"])
    full_name = (message.text or "").strip()
    svc.users.add_by_admin(target_id, full_name, decided_by=message.from_user.id)
    await message.answer(f"Добавлен: {full_name} (id {target_id}).")
    await state.clear()


def register(dp: Dispatcher, svc: Services) -> None:
    """Wire the /admin command, callbacks, and add-by-id FSM. Call before the
    generic text handler so the /admin command and FSM states take priority."""

    @dp.message(Command("admin"))
    async def _open(message: Message) -> None:
        await open_panel(message, svc)

    @dp.callback_query(F.data == "adm:panel")
    async def _panel(callback: CallbackQuery) -> None:
        await show_panel(callback, svc)

    @dp.callback_query(F.data == "adm:users")
    async def _users(callback: CallbackQuery) -> None:
        await on_users(callback, svc)

    @dp.callback_query(F.data == "adm:requests")
    async def _requests(callback: CallbackQuery) -> None:
        await on_requests(callback, svc)

    @dp.callback_query(F.data == "adm:admins")
    async def _admins(callback: CallbackQuery) -> None:
        await on_admins(callback, svc)

    @dp.callback_query(F.data == "adm:add")
    async def _add(callback: CallbackQuery, state) -> None:
        await on_add_start(callback, svc, state)

    @dp.callback_query(F.data.startswith("usr:"))
    async def _detail(callback: CallbackQuery) -> None:
        await on_user_detail(callback, svc)

    @dp.callback_query(F.data.startswith("act:"))
    async def _action(callback: CallbackQuery) -> None:
        await on_action(callback, svc)

    @dp.message(AdminFSM.awaiting_add_id)
    async def _add_id(message: Message, state) -> None:
        await add_id_received(message, state, svc)

    @dp.message(AdminFSM.awaiting_add_name)
    async def _add_name(message: Message, state) -> None:
        await add_name_received(message, state, svc)
