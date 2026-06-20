"""Runtime dependency bundle passed to the aiogram handlers."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic_ai import Agent

from .archive import ChatArchive
from .config import DepartmentConfig
from .storage.users import UserStore


@dataclass
class Services:
    cfg: DepartmentConfig
    agent: Agent
    users: UserStore
    archive: ChatArchive
    env_admin_ids: set[int]
    admin_secret: str | None
