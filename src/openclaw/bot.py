"""aiogram v3 handlers and dispatcher wiring."""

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
from pydantic_ai import Agent

from .agent import Deps
from .config import DepartmentConfig, MenuItem
from .sessions import SessionStore

log = logging.getLogger(__name__)

DENIED = "Извините, у вас нет доступа к этому боту."
ERROR = "Упс, что-то пошло не так. Попробуйте ещё раз."


def allowed(cfg: DepartmentConfig, user_id: int) -> bool:
    return not cfg.access.allowed_users or user_id in cfg.access.allowed_users


def menu_keyboard(menu: list[MenuItem]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=item.label, callback_data=f"menu:{item.id}")]
        for item in menu
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def find_item(cfg: DepartmentConfig, item_id: str) -> MenuItem | None:
    return next((item for item in cfg.ui.menu if item.id == item_id), None)


async def handle_start(message: Message, cfg: DepartmentConfig) -> None:
    if message.from_user is None:  # channel posts / anonymous admins have no user
        return
    if not allowed(cfg, message.from_user.id):
        await message.answer(DENIED)
        return
    await message.answer(cfg.ui.greeting, reply_markup=menu_keyboard(cfg.ui.menu))


async def handle_menu(callback: CallbackQuery, cfg: DepartmentConfig) -> None:
    item = find_item(cfg, (callback.data or "").removeprefix("menu:"))
    label = item.label if item else "задача"
    if callback.message is not None:  # None if the original message is too old
        await callback.message.answer(f"Опишите детали для «{label}», и я помогу.")
    await callback.answer()


async def handle_text(
    message: Message,
    cfg: DepartmentConfig,
    agent: Agent,
    sessions: SessionStore,
) -> None:
    if message.from_user is None:  # channel posts / anonymous admins have no user
        return
    if not allowed(cfg, message.from_user.id):
        await message.answer(DENIED)
        return
    user_id = message.from_user.id
    history = sessions.get(user_id)
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    try:
        result = await agent.run(
            message.text,
            message_history=history,
            deps=Deps(cfg.department.id, user_id),
        )
    except Exception:
        log.exception("agent run failed")
        await message.answer(ERROR)
        return
    sessions.set(user_id, result.all_messages())
    await message.answer(result.output)


def build_dispatcher(
    cfg: DepartmentConfig, agent: Agent, sessions: SessionStore
) -> Dispatcher:
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def _start(message: Message) -> None:
        await handle_start(message, cfg)

    @dp.callback_query(F.data.startswith("menu:"))
    async def _menu(callback: CallbackQuery) -> None:
        await handle_menu(callback, cfg)

    @dp.message(F.text)
    async def _text(message: Message) -> None:
        await handle_text(message, cfg, agent, sessions)

    return dp
