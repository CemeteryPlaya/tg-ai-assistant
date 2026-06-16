"""Test factories for building configs without repeating boilerplate."""

from __future__ import annotations

from openclaw.config import DepartmentConfig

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
