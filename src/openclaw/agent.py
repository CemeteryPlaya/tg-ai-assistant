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
    if cfg.system_prompt_file is None:
        # Guaranteed by AgentCfg's validator, but raise explicitly so the error
        # survives `python -O` (which strips asserts) and stays readable.
        raise ValueError("AgentCfg has neither system_prompt nor system_prompt_file")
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
