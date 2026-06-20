"""SQLite connection and schema for the per-department user store."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    telegram_id  INTEGER PRIMARY KEY,
    full_name    TEXT NOT NULL DEFAULT '',
    username     TEXT,
    tg_name      TEXT,
    status       TEXT NOT NULL,
    role         TEXT NOT NULL DEFAULT 'employee',
    source       TEXT,
    requested_at TEXT,
    decided_at   TEXT,
    decided_by   INTEGER,
    updated_at   TEXT
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    """Create the ``users`` table if it does not exist (idempotent)."""
    conn.executescript(SCHEMA)
    conn.commit()


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open (creating the parent dir if needed) and return a ready connection."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    return conn
