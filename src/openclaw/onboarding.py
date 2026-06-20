"""Self-service access request flow (FSM) and request approve/deny callbacks."""

from __future__ import annotations

import logging

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from .access import can_manage_access, resolve_role
from .services import Services

log = logging.getLogger(__name__)

ASK_NAME = (
    "У вас нет доступа к боту. Отправьте, пожалуйста, ваше ФИО, "
    "чтобы запросить доступ у администратора."
)
REQUEST_SENT = (
    "Заявка отправлена, ожидайте подтверждения.\n"
    "Ваш ID: `{id}` (нажмите, чтобы скопировать) — можно переслать администратору."
)
ACCESS_GRANTED = "Доступ открыт! Можете пользоваться ботом."
NO_RIGHTS = "Недостаточно прав."


class Onboarding(StatesGroup):
    awaiting_full_name = State()


def full_tg_name(user) -> str:
    """Telegram display name (first + last), stripped."""
    parts = [user.first_name or "", getattr(user, "last_name", None) or ""]
    return " ".join(p for p in parts if p).strip()


async def start_request(message: Message, state) -> None:
    await message.answer(ASK_NAME)
    await state.set_state(Onboarding.awaiting_full_name)


async def receive_full_name(message: Message, state, svc: Services) -> None:
    user = message.from_user
    full_name = (message.text or "").strip()
    svc.users.create_request(user.id, full_name, user.username, full_tg_name(user))
    await message.answer(REQUEST_SENT.format(id=user.id), parse_mode="Markdown")
    await notify_admins(message.bot, svc, user.id, full_name, user.username)
    await state.clear()


def _admin_ids(svc: Services) -> set[int]:
    return set(svc.env_admin_ids) | {a.telegram_id for a in svc.users.list_admins()}


async def notify_admins(
    bot, svc: Services, applicant_id: int, full_name: str, username: str | None
) -> None:
    text = (
        "Новая заявка на доступ:\n"
        f"ФИО: {full_name}\n"
        f"@{username or '—'} (id `{applicant_id}`)"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить", callback_data=f"req:approve:{applicant_id}"
                ),
                InlineKeyboardButton(
                    text="❌ Отклонить", callback_data=f"req:deny:{applicant_id}"
                ),
            ]
        ]
    )
    for admin_id in _admin_ids(svc):
        try:
            await bot.send_message(admin_id, text, reply_markup=kb, parse_mode="Markdown")
        except Exception:  # admin may have blocked the bot; skip
            log.warning("could not notify admin %s", admin_id)


async def handle_decision(callback: CallbackQuery, svc: Services) -> None:
    actor = callback.from_user
    role = resolve_role(svc.users.get(actor.id), actor.id, svc.env_admin_ids)
    if not can_manage_access(role):
        await callback.answer(NO_RIGHTS, show_alert=True)
        return
    _, action, raw_id = (callback.data or "").split(":")
    applicant_id = int(raw_id)
    if action == "approve":
        svc.users.set_status(applicant_id, "active", decided_by=actor.id)
        verdict = "одобрена"
        try:
            await callback.bot.send_message(applicant_id, ACCESS_GRANTED)
        except Exception:
            log.warning("could not notify applicant %s", applicant_id)
    else:
        svc.users.set_status(applicant_id, "denied", decided_by=actor.id)
        verdict = "отклонена"
    if callback.message is not None:
        await callback.message.answer(f"Заявка {applicant_id} {verdict}.")
    await callback.answer()
