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

    # Per-department data dir for isolation; reserved for future on-disk state
    # (e.g. SQLite). Unused today since InMemorySessions keeps history in memory.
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
