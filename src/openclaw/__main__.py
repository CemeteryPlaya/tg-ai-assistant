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

from .access import parse_admin_ids
from .agent import build_agent
from .archive import ChatArchive
from .bot import build_dispatcher
from .config import load_config
from .services import Services
from .storage.db import connect
from .storage.users import UserStore


def setup_logging(department_id: str, level: str) -> None:
    # Call once per process: logging.basicConfig is a no-op on subsequent calls.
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

    token = os.environ.get(cfg.department.bot_token_env)
    if not token:
        log.error("Env var %s is not set", cfg.department.bot_token_env)
        raise SystemExit(1)

    # Per-department state: SQLite whitelist/roles + JSONL chat archive.
    data_dir = Path("data", cfg.department.id)
    users = UserStore(connect(data_dir / "openclaw.db"))
    archive = ChatArchive(data_dir / "chats")

    env_admin_ids = (
        parse_admin_ids(os.environ.get(cfg.access.admin_ids_env))
        if cfg.access.admin_ids_env
        else set()
    )
    admin_secret = (
        os.environ.get(cfg.access.admin_secret_env)
        if cfg.access.admin_secret_env
        else None
    )

    # Seed pre-approved employees and ensure env super-admins have rows.
    for uid in cfg.access.allowed_users:
        users.upsert_active(uid)
    for uid in env_admin_ids:
        users.promote_super(uid)

    if not env_admin_ids and not admin_secret:
        log.warning(
            "No admin path configured (set %s or %s) — nobody can administer the bot",
            cfg.access.admin_ids_env or "access.admin_ids_env",
            cfg.access.admin_secret_env or "access.admin_secret_env",
        )

    agent = build_agent(cfg, config_path.parent)
    svc = Services(
        cfg=cfg,
        agent=agent,
        users=users,
        archive=archive,
        env_admin_ids=env_admin_ids,
        admin_secret=admin_secret,
    )
    dp = build_dispatcher(svc)
    bot = Bot(token=token)

    log.info("Starting %s (department=%s)", cfg.department.name, cfg.department.id)
    dp.run_polling(bot)


if __name__ == "__main__":
    main()
