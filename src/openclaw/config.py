"""Department configuration models and loader."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, model_validator


class DepartmentMeta(BaseModel):
    id: str
    name: str
    bot_token_env: str


class AgentCfg(BaseModel):
    provider: Literal["anthropic", "openrouter"] = "anthropic"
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
    admin_ids_env: str | None = None
    admin_secret_env: str | None = None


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
