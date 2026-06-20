"""aiogram v3 handlers and dispatcher wiring (role-gated)."""

from __future__ import annotations

import logging

from aiogram import Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from . import admin, onboarding
from .access import Role, can_manage_access, can_use_bot, resolve_role
from .agent import Deps
from .config import DepartmentConfig, MenuItem
from .onboarding import Onboarding, full_tg_name
from .services import Services

log = logging.getLogger(__name__)

ERROR = "Упс, что-то пошло не так. Попробуйте ещё раз."
PENDING_MSG = "Ваша заявка на рассмотрении. Ожидайте подтверждения администратором."
DENIED_MSG = "Доступ отклонён. Обратитесь к администратору."
NO_ACCESS = "Нет доступа."
SECRET_PROMOTED = "Вы назначены главным администратором."


def start_keyboard(cfg: DepartmentConfig, role: Role) -> InlineKeyboardMarkup | None:
    """Menu buttons from config plus an admin entry for admins. None if empty."""
    rows = [
        [InlineKeyboardButton(text=item.label, callback_data=f"menu:{item.id}")]
        for item in cfg.ui.menu
    ]
    if can_manage_access(role):
        rows.append([InlineKeyboardButton(text="🛡 Админ", callback_data="adm:panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


def find_item(cfg: DepartmentConfig, item_id: str) -> MenuItem | None:
    return next((item for item in cfg.ui.menu if item.id == item_id), None)


def resolve(svc: Services, user) -> Role:
    """Resolve the effective role; keep stored identity (username/name) fresh."""
    uid = user.id
    row = svc.users.get(uid)
    if uid in svc.env_admin_ids and row is None:
        svc.users.promote_super(uid, full_tg_name(user))
    if row is not None:
        svc.users.touch_identity(uid, user.username, full_tg_name(user))
    return resolve_role(svc.users.get(uid), uid, svc.env_admin_ids)


async def _handle_secret(message: Message, svc: Services) -> bool:
    """Promote sender to super_admin if the message is the secret word."""
    text = (message.text or "").strip()
    if not svc.admin_secret or text != svc.admin_secret:
        return False
    svc.users.promote_super(message.from_user.id, full_tg_name(message.from_user))
    await message.answer(SECRET_PROMOTED)
    try:
        await message.bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass
    return True


async def _gate_inactive(message: Message, role: Role, state) -> bool:
    """Reply for non-active roles. Returns True if the message was handled."""
    if role is Role.PENDING:
        await message.answer(PENDING_MSG)
        return True
    if role is Role.DENIED:
        await message.answer(DENIED_MSG)
        return True
    if role is Role.NONE:
        await onboarding.start_request(message, state)
        return True
    return False


async def handle_start(message: Message, svc: Services, state) -> None:
    if message.from_user is None:
        return
    role = resolve(svc, message.from_user)
    if await _gate_inactive(message, role, state):
        return
    await message.answer(svc.cfg.ui.greeting, reply_markup=start_keyboard(svc.cfg, role))


async def handle_menu(callback: CallbackQuery, svc: Services) -> None:
    if callback.from_user is None:
        return
    role = resolve(svc, callback.from_user)
    if not can_use_bot(role):
        await callback.answer(NO_ACCESS, show_alert=True)
        return
    item = find_item(svc.cfg, (callback.data or "").removeprefix("menu:"))
    label = item.label if item else "задача"
    if callback.message is not None:
        await callback.message.answer(f"Опишите детали для «{label}», и я помогу.")
    await callback.answer()


async def handle_text(message: Message, svc: Services, state) -> None:
    if message.from_user is None:
        return
    if await _handle_secret(message, svc):
        return
    role = resolve(svc, message.from_user)
    if await _gate_inactive(message, role, state):
        return

    user = message.from_user
    row = svc.users.get(user.id)
    name = (row.full_name if row else "") or full_tg_name(user)
    history = svc.archive.load_history(user.id)
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    try:
        result = await svc.agent.run(
            message.text,
            message_history=history,
            deps=Deps(svc.cfg.department.id, user.id),
        )
    except Exception:
        log.exception("agent run failed")
        await message.answer(ERROR)
        return
    svc.archive.append(user.id, name, "in", message.text)
    svc.archive.append(user.id, name, "out", result.output)
    await message.answer(result.output)


def build_dispatcher(svc: Services) -> Dispatcher:
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def _start(message: Message, state) -> None:
        await handle_start(message, svc, state)

    @dp.callback_query(F.data.startswith("menu:"))
    async def _menu(callback: CallbackQuery) -> None:
        await handle_menu(callback, svc)

    @dp.callback_query(F.data.startswith("req:"))
    async def _req(callback: CallbackQuery) -> None:
        await onboarding.handle_decision(callback, svc)

    @dp.message(Onboarding.awaiting_full_name)
    async def _name(message: Message, state) -> None:
        await onboarding.receive_full_name(message, state, svc)

    # /admin command + admin callbacks + add-by-id FSM — must be registered
    # before the generic text catch-all below.
    admin.register(dp, svc)

    @dp.message(F.text)
    async def _text(message: Message, state) -> None:
        await handle_text(message, svc, state)

    return dp
