# TG AI Assistant Template (MVP) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reusable Python Telegram-bot template where each department runs as its own process and answers messages via a Pydantic AI agent using department-specific instructions.

**Architecture:** One codebase, run as a separate process per department (`python -m openclaw --config config/<dept>.yaml`). Each process loads a validated YAML config, builds a Pydantic AI `Agent` (instructions from config), serves Telegram via aiogram v3 long-polling, and keeps per-user conversation history in memory. Department `id` drives isolated `data/<id>/` and `logs/<id>.log`. Tools/permissions/computer-use are deferred to later phases.

**Tech Stack:** Python 3.10+, Pydantic AI (Anthropic provider), aiogram v3, PyYAML, python-dotenv; pytest + pytest-asyncio for tests (no real API calls — `ALLOW_MODEL_REQUESTS=False`).

**Spec:** `docs/superpowers/specs/2026-06-16-tg-ai-assistant-template-design.md`

---

## File Structure

| File | Responsibility |
|---|---|
| `pyproject.toml` | Package metadata, deps, pytest config |
| `.gitignore` | Ignore `data/`, `logs/`, `.env`, caches |
| `.env.example` | Documents required env vars |
| `src/openclaw/__init__.py` | Package marker |
| `src/openclaw/config.py` | Pydantic config models + `load_config()` |
| `src/openclaw/sessions.py` | `SessionStore` protocol + `InMemorySessions` |
| `src/openclaw/agent.py` | `Deps`, `load_prompt()`, `build_agent()` |
| `src/openclaw/bot.py` | aiogram handlers + `build_dispatcher()` |
| `src/openclaw/__main__.py` | CLI entry point: load config, wire, run polling |
| `config/hr.example.yaml` | Example department config (HR) |
| `config/prompts/hr.md` | HR instructions (markdown) |
| `tests/conftest.py` | Disables real model requests; pytest setup |
| `tests/factories.py` | `make_config()` test helper |
| `tests/test_config.py` | Config validation/loading tests |
| `tests/test_sessions.py` | Session store tests |
| `tests/test_agent.py` | Agent factory tests (TestModel/FunctionModel) |
| `tests/test_bot.py` | Handler tests (mocked aiogram objects) |
| `tests/test_wiring.py` | Example config wires end-to-end without errors |
| `README.md` | Setup + how to add a department |

---

## Task 0: Project scaffold

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `.env.example`
- Create: `src/openclaw/__init__.py`
- Create: `tests/conftest.py`
- Test: `tests/test_smoke.py`

- [ ] **Step 1: Initialize git**

```bash
cd d:/tg-ai-assistant-template
git init
```

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "openclaw"
version = "0.1.0"
description = "Department Telegram AI assistant template (one process per bot)"
requires-python = ">=3.10"
dependencies = [
    "pydantic-ai>=1.0",
    "aiogram>=3.7",
    "pyyaml>=6.0",
    "python-dotenv>=1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-cov>=5.0",
]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 3: Create `.gitignore`**

```gitignore
__pycache__/
*.py[cod]
.venv/
venv/
.env
data/
logs/
.pytest_cache/
*.egg-info/
.coverage
```

- [ ] **Step 4: Create `.env.example`**

```dotenv
# Anthropic API key for the agent
ANTHROPIC_API_KEY=sk-ant-xxxxxxxx

# Telegram bot token for the HR department (one per bot)
HR_BOT_TOKEN=123456789:AA...

# Optional log level (DEBUG/INFO/WARNING)
LOG_LEVEL=INFO
```

- [ ] **Step 5: Create `src/openclaw/__init__.py`**

```python
"""OpenClaw: department Telegram AI assistant template."""

__version__ = "0.1.0"
```

- [ ] **Step 6: Create `tests/conftest.py`**

```python
"""Shared pytest setup: forbid real model requests in the whole suite."""

from pydantic_ai import models

# Any accidental real call to a provider raises instead of hitting the network.
models.ALLOW_MODEL_REQUESTS = False
```

- [ ] **Step 7: Write the smoke test**

```python
# tests/test_smoke.py
def test_package_imports():
    import openclaw

    assert openclaw.__version__ == "0.1.0"
```

- [ ] **Step 8: Install and run the smoke test**

Run:
```bash
python -m venv .venv && . .venv/Scripts/activate && pip install -e ".[dev]"
pytest tests/test_smoke.py -v
```
Expected: PASS (1 passed). On Linux/macOS use `. .venv/bin/activate`.

- [ ] **Step 9: Commit**

```bash
git add pyproject.toml .gitignore .env.example src/openclaw/__init__.py tests/conftest.py tests/test_smoke.py
git commit -m "$(printf 'chore: scaffold openclaw package and pytest setup\n\nCo-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>')"
```

---

## Task 1: Config models and loader

**Files:**
- Create: `src/openclaw/config.py`
- Create: `tests/factories.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_config.py
from pathlib import Path

import pytest
from pydantic import ValidationError

from openclaw.config import DepartmentConfig, load_config


def _base_dict(**agent_overrides):
    agent = {"model": "claude-sonnet-4-6", "max_tokens": 256}
    agent.update(agent_overrides)
    return {
        "department": {"id": "hr", "name": "HR", "bot_token_env": "HR_BOT_TOKEN"},
        "agent": agent,
        "ui": {"greeting": "Привет!", "menu": [{"id": "leave", "label": "Отпуск"}]},
        "access": {"allowed_users": [111]},
    }


def test_valid_config_parses():
    cfg = DepartmentConfig.model_validate(_base_dict(system_prompt="Ты HR-ассистент."))
    assert cfg.department.id == "hr"
    assert cfg.agent.system_prompt == "Ты HR-ассистент."
    assert cfg.ui.menu[0].id == "leave"
    assert cfg.access.allowed_users == [111]


def test_defaults_applied():
    data = _base_dict(system_prompt="x")
    del data["access"]
    cfg = DepartmentConfig.model_validate(data)
    assert cfg.access.allowed_users == []
    assert cfg.agent.max_tokens == 256


def test_rejects_both_prompt_sources():
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(
            _base_dict(system_prompt="x", system_prompt_file="prompts/hr.md")
        )


def test_rejects_no_prompt_source():
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(_base_dict())


def test_rejects_missing_required_field():
    data = _base_dict(system_prompt="x")
    del data["department"]["id"]
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(data)


def test_load_config_reads_yaml(tmp_path: Path):
    yaml_text = (
        "department:\n"
        "  id: hr\n"
        "  name: HR\n"
        "  bot_token_env: HR_BOT_TOKEN\n"
        "agent:\n"
        "  model: claude-sonnet-4-6\n"
        "  system_prompt: 'Ты HR-ассистент.'\n"
        "ui:\n"
        "  greeting: 'Привет!'\n"
        "  menu: []\n"
    )
    p = tmp_path / "hr.yaml"
    p.write_text(yaml_text, encoding="utf-8")
    cfg = load_config(p)
    assert cfg.department.name == "HR"
    assert cfg.agent.system_prompt == "Ты HR-ассистент."
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'openclaw.config'`.

- [ ] **Step 3: Implement `src/openclaw/config.py`**

```python
"""Department configuration models and loader."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, model_validator


class DepartmentMeta(BaseModel):
    id: str
    name: str
    bot_token_env: str


class AgentCfg(BaseModel):
    model: str = "claude-sonnet-4-6"
    system_prompt: str | None = None
    system_prompt_file: str | None = None
    max_tokens: int = 2048

    @model_validator(mode="after")
    def _exactly_one_prompt_source(self) -> "AgentCfg":
        has_inline = self.system_prompt is not None
        has_file = self.system_prompt_file is not None
        if has_inline == has_file:
            raise ValueError(
                "Specify exactly one of 'system_prompt' or 'system_prompt_file'"
            )
        return self


class MenuItem(BaseModel):
    id: str
    label: str


class UICfg(BaseModel):
    greeting: str
    menu: list[MenuItem] = []


class AccessCfg(BaseModel):
    allowed_users: list[int] = []


class DepartmentConfig(BaseModel):
    department: DepartmentMeta
    agent: AgentCfg
    ui: UICfg
    access: AccessCfg = AccessCfg()


def load_config(path: str | Path) -> DepartmentConfig:
    """Read and validate a department YAML config."""
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return DepartmentConfig.model_validate(data)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_config.py -v`
Expected: PASS (6 passed).

- [ ] **Step 5: Create `tests/factories.py` (shared helper for later tasks)**

```python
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
```

- [ ] **Step 6: Commit**

```bash
git add src/openclaw/config.py tests/test_config.py tests/factories.py
git commit -m "$(printf 'feat: department config models and YAML loader\n\nCo-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>')"
```

---

## Task 2: Session store

**Files:**
- Create: `src/openclaw/sessions.py`
- Test: `tests/test_sessions.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_sessions.py
from openclaw.sessions import InMemorySessions

# Plain strings stand in for ModelMessage objects; the store does not inspect them.


def test_get_unknown_user_returns_empty():
    s = InMemorySessions()
    assert s.get(1) == []


def test_set_then_get_roundtrip():
    s = InMemorySessions()
    s.set(1, ["a", "b"])
    assert s.get(1) == ["a", "b"]


def test_users_are_isolated():
    s = InMemorySessions()
    s.set(1, ["u1"])
    s.set(2, ["u2"])
    assert s.get(1) == ["u1"]
    assert s.get(2) == ["u2"]


def test_history_trimmed_to_max():
    s = InMemorySessions(max_messages=2)
    s.set(1, ["a", "b", "c", "d"])
    assert s.get(1) == ["c", "d"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_sessions.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'openclaw.sessions'`.

- [ ] **Step 3: Implement `src/openclaw/sessions.py`**

```python
"""Per-user conversation history storage (in-memory for MVP)."""

from __future__ import annotations

from typing import Protocol

from pydantic_ai.messages import ModelMessage


class SessionStore(Protocol):
    def get(self, user_id: int) -> list[ModelMessage]: ...
    def set(self, user_id: int, messages: list[ModelMessage]) -> None: ...


class InMemorySessions:
    """Keeps the last ``max_messages`` messages per user in process memory."""

    def __init__(self, max_messages: int = 40) -> None:
        self._store: dict[int, list[ModelMessage]] = {}
        self._max = max_messages

    def get(self, user_id: int) -> list[ModelMessage]:
        return self._store.get(user_id, [])

    def set(self, user_id: int, messages: list[ModelMessage]) -> None:
        self._store[user_id] = list(messages)[-self._max :]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_sessions.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add src/openclaw/sessions.py tests/test_sessions.py
git commit -m "$(printf 'feat: in-memory per-user session store\n\nCo-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>')"
```

---

## Task 3: Agent factory

**Files:**
- Create: `src/openclaw/agent.py`
- Test: `tests/test_agent.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_agent.py
from pathlib import Path

from pydantic_ai import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.test import TestModel

from openclaw.agent import Deps, build_agent, load_prompt
from openclaw.config import AgentCfg
from tests.factories import MARKER, make_config


def test_load_prompt_inline(tmp_path: Path):
    cfg = AgentCfg(system_prompt="inline text")
    assert load_prompt(cfg, tmp_path) == "inline text"


def test_load_prompt_from_file(tmp_path: Path):
    (tmp_path / "p.md").write_text("file text", encoding="utf-8")
    cfg = AgentCfg(system_prompt_file="p.md")
    assert load_prompt(cfg, tmp_path) == "file text"


def test_instructions_reach_model(tmp_path: Path):
    cfg = make_config()  # inline system_prompt contains MARKER
    agent = build_agent(cfg, tmp_path)
    captured: dict[str, str | None] = {}

    def model_fn(messages, info):
        # Pydantic AI attaches agent instructions to the current ModelRequest.
        captured["instructions"] = messages[-1].instructions
        return ModelResponse(parts=[TextPart(content="ok")])

    with agent.override(model=FunctionModel(model_fn)):
        result = agent.run_sync("привет", deps=Deps("hr", 1))

    assert result.output == "ok"
    assert MARKER in (captured["instructions"] or "")


def test_history_accumulates(tmp_path: Path):
    cfg = make_config()
    agent = build_agent(cfg, tmp_path)
    with agent.override(model=TestModel()):
        r1 = agent.run_sync("first", deps=Deps("hr", 1))
        r2 = agent.run_sync(
            "second", message_history=r1.all_messages(), deps=Deps("hr", 1)
        )
    assert len(r2.all_messages()) > len(r1.all_messages())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_agent.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'openclaw.agent'`.

- [ ] **Step 3: Implement `src/openclaw/agent.py`**

```python
"""Pydantic AI agent factory built from a department config."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic_ai import Agent

from .config import AgentCfg, DepartmentConfig


@dataclass
class Deps:
    """Per-request context. Extended in later phases (tools/permissions)."""

    department_id: str
    user_id: int


def load_prompt(cfg: AgentCfg, base_dir: Path) -> str:
    """Return the instructions text, inline or read from a file relative to base_dir."""
    if cfg.system_prompt is not None:
        return cfg.system_prompt
    assert cfg.system_prompt_file is not None  # guaranteed by AgentCfg validator
    return (base_dir / cfg.system_prompt_file).read_text(encoding="utf-8")


def build_agent(cfg: DepartmentConfig, base_dir: Path) -> Agent[Deps, str]:
    """Construct the department agent. base_dir resolves any prompt file path."""
    return Agent(
        f"anthropic:{cfg.agent.model}",
        deps_type=Deps,
        output_type=str,
        instructions=load_prompt(cfg.agent, base_dir),
        model_settings={"max_tokens": cfg.agent.max_tokens},
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_agent.py -v`
Expected: PASS (4 passed).
Note: if `messages[-1].instructions` raises `AttributeError`, inspect the captured `messages` (Pydantic AI may expose instructions on the `ModelRequest`; print `messages[-1]` to confirm the attribute) and adjust the assertion accordingly — the rest of the test is correct.

- [ ] **Step 5: Commit**

```bash
git add src/openclaw/agent.py tests/test_agent.py
git commit -m "$(printf 'feat: pydantic-ai agent factory from department config\n\nCo-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>')"
```

---

## Task 4: Bot handlers

**Files:**
- Create: `src/openclaw/bot.py`
- Test: `tests/test_bot.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_bot.py
from unittest.mock import AsyncMock, MagicMock

from openclaw.bot import (
    DENIED,
    allowed,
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_bot.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'openclaw.bot'`.

- [ ] **Step 3: Implement `src/openclaw/bot.py`**

```python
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
    if not allowed(cfg, message.from_user.id):
        await message.answer(DENIED)
        return
    await message.answer(cfg.ui.greeting, reply_markup=menu_keyboard(cfg.ui.menu))


async def handle_menu(callback: CallbackQuery, cfg: DepartmentConfig) -> None:
    item = find_item(cfg, (callback.data or "").removeprefix("menu:"))
    label = item.label if item else "задача"
    await callback.message.answer(f"Опишите детали для «{label}», и я помогу.")
    await callback.answer()


async def handle_text(
    message: Message,
    cfg: DepartmentConfig,
    agent: Agent,
    sessions: SessionStore,
) -> None:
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_bot.py -v`
Expected: PASS (9 passed).

- [ ] **Step 5: Commit**

```bash
git add src/openclaw/bot.py tests/test_bot.py
git commit -m "$(printf 'feat: telegram handlers and dispatcher wiring\n\nCo-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>')"
```

---

## Task 5: Entry point, example config, README

**Files:**
- Create: `src/openclaw/__main__.py`
- Create: `config/hr.example.yaml`
- Create: `config/prompts/hr.md`
- Create: `README.md`
- Test: `tests/test_wiring.py`

- [ ] **Step 1: Create the example prompt `config/prompts/hr.md`**

```markdown
Ты — HR-ассистент компании. Помогаешь сотрудникам с типовыми кадровыми вопросами:
отпуска, больничные, политики компании, онбординг.

Правила:
- Отвечай кратко, по-деловому и доброжелательно, на русском языке.
- Если данных не хватает — задай уточняющий вопрос.
- Не выдумывай внутренние политики, которых не знаешь; предложи уточнить у HR-отдела.
- Никогда не запрашивай и не храни пароли или иные секреты.
```

- [ ] **Step 2: Create the example config `config/hr.example.yaml`**

```yaml
department:
  id: hr
  name: "HR-ассистент"
  bot_token_env: HR_BOT_TOKEN

agent:
  model: claude-sonnet-4-6
  system_prompt_file: prompts/hr.md
  max_tokens: 2048

ui:
  greeting: |
    Привет! Я HR-ассистент 🤝
    Помогу с типовыми задачами. Выберите кнопку или просто напишите вопрос.
  menu:
    - { id: leave_request, label: "🏖 Заявка на отпуск" }
    - { id: policy_q,      label: "📋 Вопрос по политикам" }
    - { id: onboarding,    label: "🚀 Онбординг сотрудника" }

access:
  allowed_users: []
```

- [ ] **Step 3: Write the failing wiring test**

```python
# tests/test_wiring.py
from pathlib import Path

from openclaw.agent import build_agent
from openclaw.bot import build_dispatcher
from openclaw.config import load_config
from openclaw.sessions import InMemorySessions

CONFIG = Path("config/hr.example.yaml")


def test_example_config_loads_and_wires():
    cfg = load_config(CONFIG)
    assert cfg.department.id == "hr"
    # Prompt file is resolved relative to the config file's directory.
    agent = build_agent(cfg, CONFIG.parent)
    dp = build_dispatcher(cfg, agent, InMemorySessions())
    assert dp is not None
```

- [ ] **Step 4: Run the wiring test to verify it fails**

Run: `pytest tests/test_wiring.py -v`
Expected: FAIL — `config/hr.example.yaml` exists (steps 1-2) but the test asserts wiring; it will fail only if a path/import is wrong. If steps 1-2 are complete it may already PASS. If it PASSES here, that is acceptable (no new code needed for wiring); continue to Step 5 to add the entry point.

- [ ] **Step 5: Implement `src/openclaw/__main__.py`**

```python
"""CLI entry point: run one department bot from a YAML config.

Usage: python -m openclaw --config config/hr.yaml
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from aiogram import Bot
from dotenv import load_dotenv

from .agent import build_agent
from .bot import build_dispatcher
from .config import load_config
from .sessions import InMemorySessions


def setup_logging(department_id: str, level: str) -> None:
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_dir / f"{department_id}.log", encoding="utf-8"),
        ],
    )


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(prog="openclaw")
    parser.add_argument("--config", required=True, help="Path to department YAML config")
    args = parser.parse_args()

    config_path = Path(args.config)
    cfg = load_config(config_path)

    setup_logging(cfg.department.id, os.environ.get("LOG_LEVEL", "INFO"))
    log = logging.getLogger("openclaw")

    Path("data", cfg.department.id).mkdir(parents=True, exist_ok=True)

    token = os.environ.get(cfg.department.bot_token_env)
    if not token:
        log.error("Env var %s is not set", cfg.department.bot_token_env)
        raise SystemExit(1)
    if not cfg.access.allowed_users:
        log.warning("access.allowed_users is empty — bot is open to ALL users")

    agent = build_agent(cfg, config_path.parent)
    sessions = InMemorySessions()
    dp = build_dispatcher(cfg, agent, sessions)
    bot = Bot(token=token)

    log.info("Starting %s (department=%s)", cfg.department.name, cfg.department.id)
    dp.run_polling(bot)


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Run the wiring test to verify it passes**

Run: `pytest tests/test_wiring.py -v`
Expected: PASS (1 passed).

- [ ] **Step 7: Create `README.md`**

```markdown
# OpenClaw — Department Telegram AI Assistant Template

One codebase, one process per department bot. Each bot reads its own YAML config,
answers messages with a Pydantic AI (Claude) agent using department-specific
instructions, and keeps per-user conversation context in memory.

## Setup

1. `python -m venv .venv && . .venv/Scripts/activate` (Linux/macOS: `. .venv/bin/activate`)
2. `pip install -e ".[dev]"`
3. `cp .env.example .env` and fill in `ANTHROPIC_API_KEY` and each bot token.

## Run a bot

```bash
python -m openclaw --config config/hr.yaml
```

Run each department in its own process (own logs in `logs/<id>.log`, data in `data/<id>/`).

## Add a new department

1. Create `config/<dept>.yaml` (copy `config/hr.example.yaml`).
2. Set a unique `department.id` and a `bot_token_env` name (e.g. `FINANCE_BOT_TOKEN`).
3. Write instructions in `config/prompts/<dept>.md`.
4. Add the token to `.env` and start another process with `--config config/<dept>.yaml`.

## Test

```bash
pytest -q
```

Tests never call the real API (`ALLOW_MODEL_REQUESTS=False`), so no key is needed.
```

- [ ] **Step 8: Run the full suite**

Run: `pytest -q`
Expected: PASS (all tests from Tasks 0–5 green).

- [ ] **Step 9: Commit**

```bash
git add src/openclaw/__main__.py config/hr.example.yaml config/prompts/hr.md README.md tests/test_wiring.py
git commit -m "$(printf 'feat: CLI entry point, example HR config, and README\n\nCo-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>')"
```

---

## Task 6: Manual end-to-end smoke (real Telegram + Claude)

This task is manual verification — it requires real credentials and is not automated.

**Files:** none (uses `.env` + `config/hr.example.yaml`).

- [ ] **Step 1: Prepare credentials**

Copy `config/hr.example.yaml` to `config/hr.yaml`. In `.env`, set `ANTHROPIC_API_KEY` and
`HR_BOT_TOKEN` (from @BotFather). For a safe test, set `access.allowed_users` in
`config/hr.yaml` to your own Telegram numeric user id.

- [ ] **Step 2: Start the bot**

Run: `python -m openclaw --config config/hr.yaml`
Expected: log line `Starting HR-ассистент (department=hr)` and no errors; `logs/hr.log` created.

- [ ] **Step 3: Verify in Telegram**

- Send `/start` → bot replies with the greeting and 3 inline buttons.
- Tap "🏖 Заявка на отпуск" → bot replies with the seed prompt.
- Send a free-form question (e.g. "Сколько дней отпуска положено?") → bot replies via Claude.
- Send a follow-up that depends on the previous message → context is retained.

- [ ] **Step 4: Confirm and stop**

Stop with Ctrl+C. Confirm `logs/hr.log` contains the request/response activity.
Do NOT commit `config/hr.yaml` or `.env` (both git-ignored).

---

## Self-Review (completed during planning)

**Spec coverage:**
- Process-per-bot, isolated data/logs → Task 5 (`setup_logging`, `data/<id>/`), README.
- Pydantic AI agent with department instructions → Task 3.
- Telegram connect, `/start`, menu stubs, free-form answers → Task 4 + Task 5.
- Config + secrets per department, validation at startup → Task 1 + Task 5 (`load_config`, token check).
- In-memory history with growth bound → Task 2.
- Access control (`allowed_users`) → Task 4 (`allowed`).
- Tests without real API (`ALLOW_MODEL_REQUESTS=False`) → Task 0 conftest, used throughout.
- Acceptance criteria from spec §10 → covered by Tasks 1–5 automated tests + Task 6 manual smoke.
- Deferred (tools, permissions, tasks menu, computer-use, SQLite, webhook) → explicitly out of scope per spec §2; not planned. Correct.

**Placeholder scan:** No TBD/TODO; every code/command step contains complete content.

**Type consistency:** `Deps(department_id, user_id)`, `build_agent(cfg, base_dir)`, `load_prompt(AgentCfg, base_dir)`, `load_config(path)`, `InMemorySessions.get/set`, `handle_start/handle_menu/handle_text`, `build_dispatcher(cfg, agent, sessions)`, `allowed(cfg, user_id)`, `menu_keyboard(menu)` — names and signatures consistent across tasks and tests.
