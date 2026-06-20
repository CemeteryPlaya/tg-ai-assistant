"""Test factories for building configs and fake aiogram objects."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from openclaw.agent import build_agent
from openclaw.archive import ChatArchive
from openclaw.config import DepartmentConfig
from openclaw.services import Services
from openclaw.storage.db import connect
from openclaw.storage.users import UserStore

MARKER = "DEPT-MARKER-HR"


def make_config(
    *,
    allowed_users: list[int] | None = None,
    system_prompt: str = f"Ты HR-ассистент. {MARKER}",
    menu: list[dict] | None = None,
) -> DepartmentConfig:
    return DepartmentConfig.model_validate(
        {
            "department": {"id": "hr", "name": "HR", "bot_token_env": "HR_BOT_TOKEN"},
            "agent": {
                "model": "claude-sonnet-4-6",
                "system_prompt": system_prompt,
                "max_tokens": 256,
            },
            "ui": {
                "greeting": "Привет! Я HR-ассистент.",
                "menu": menu
                or [{"id": "leave_request", "label": "🏖 Заявка на отпуск"}],
            },
            "access": {"allowed_users": allowed_users or []},
        }
    )


def make_services(
    tmp_path: Path,
    *,
    env_admin_ids: set[int] | None = None,
    admin_secret: str | None = None,
    allowed_users: list[int] | None = None,
) -> Services:
    """Build a Services bundle on a temp SQLite db + chat archive."""
    cfg = make_config(allowed_users=allowed_users or [])
    return Services(
        cfg=cfg,
        agent=build_agent(cfg, tmp_path),
        users=UserStore(connect(tmp_path / "db.sqlite")),
        archive=ChatArchive(tmp_path / "chats"),
        env_admin_ids=set(env_admin_ids or set()),
        admin_secret=admin_secret,
    )


class FakeBot:
    """Records outgoing API calls instead of hitting Telegram."""

    def __init__(self) -> None:
        self.sent: list[SimpleNamespace] = []
        self.deleted: list[tuple[int, int]] = []
        self.actions: list[tuple[int, str]] = []

    async def send_message(self, chat_id, text, reply_markup=None, parse_mode=None):
        self.sent.append(
            SimpleNamespace(
                chat_id=chat_id, text=text, reply_markup=reply_markup, parse_mode=parse_mode
            )
        )

    async def delete_message(self, chat_id, message_id):
        self.deleted.append((chat_id, message_id))

    async def send_chat_action(self, chat_id, action):
        self.actions.append((chat_id, action))


def make_user(user_id: int, username: str | None = None, first_name: str = "U", last_name=None):
    return SimpleNamespace(
        id=user_id, username=username, first_name=first_name, last_name=last_name
    )


class FakeMessage:
    def __init__(self, text, user, bot, message_id: int = 1):
        self.text = text
        self.from_user = user
        self.bot = bot
        self.chat = SimpleNamespace(id=user.id)
        self.message_id = message_id
        self.answers: list[SimpleNamespace] = []

    async def answer(self, text, reply_markup=None, parse_mode=None):
        self.answers.append(
            SimpleNamespace(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
        )


class FakeCallback:
    def __init__(self, data, user, message, bot):
        self.data = data
        self.from_user = user
        self.message = message
        self.bot = bot
        self.answers: list[SimpleNamespace] = []

    async def answer(self, text=None, show_alert=False):
        self.answers.append(SimpleNamespace(text=text, show_alert=show_alert))


class FakeState:
    """Minimal stand-in for aiogram's FSMContext."""

    def __init__(self) -> None:
        self._state = None
        self._data: dict = {}

    async def set_state(self, state=None):
        self._state = state

    async def get_state(self):
        return self._state

    async def update_data(self, **kwargs):
        self._data.update(kwargs)
        return dict(self._data)

    async def get_data(self):
        return dict(self._data)

    async def clear(self):
        self._state = None
        self._data = {}
