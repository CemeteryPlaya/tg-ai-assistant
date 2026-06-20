"""Repository over the SQLite ``users`` table (whitelist, roles, requests)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class UserRow:
    telegram_id: int
    full_name: str
    username: str | None
    tg_name: str | None
    status: str
    role: str
    source: str | None
    requested_at: str | None
    decided_at: str | None
    decided_by: int | None
    updated_at: str | None


def _row(r: sqlite3.Row) -> UserRow:
    return UserRow(
        telegram_id=r["telegram_id"],
        full_name=r["full_name"],
        username=r["username"],
        tg_name=r["tg_name"],
        status=r["status"],
        role=r["role"],
        source=r["source"],
        requested_at=r["requested_at"],
        decided_at=r["decided_at"],
        decided_by=r["decided_by"],
        updated_at=r["updated_at"],
    )


class UserStore:
    """CRUD over one department's ``users`` table. One process per department."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # --- reads -------------------------------------------------------------
    def get(self, telegram_id: int) -> UserRow | None:
        r = self._conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        return _row(r) if r else None

    def list_all(self) -> list[UserRow]:
        rows = self._conn.execute(
            "SELECT * FROM users ORDER BY full_name, telegram_id"
        ).fetchall()
        return [_row(r) for r in rows]

    def list_by_status(self, status: str) -> list[UserRow]:
        rows = self._conn.execute(
            "SELECT * FROM users WHERE status = ? ORDER BY full_name, telegram_id",
            (status,),
        ).fetchall()
        return [_row(r) for r in rows]

    def list_admins(self) -> list[UserRow]:
        rows = self._conn.execute(
            "SELECT * FROM users WHERE status = 'active' "
            "AND role IN ('admin', 'super_admin') ORDER BY full_name, telegram_id"
        ).fetchall()
        return [_row(r) for r in rows]

    # --- writes ------------------------------------------------------------
    def create_request(
        self,
        telegram_id: int,
        full_name: str,
        username: str | None,
        tg_name: str | None,
    ) -> None:
        now = _now()
        self._conn.execute(
            """
            INSERT INTO users (telegram_id, full_name, username, tg_name, status,
                               role, source, requested_at, updated_at)
            VALUES (?, ?, ?, ?, 'pending', 'employee', 'self', ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                full_name=excluded.full_name,
                username=excluded.username,
                tg_name=excluded.tg_name,
                status='pending',
                source='self',
                requested_at=excluded.requested_at,
                updated_at=excluded.updated_at
            """,
            (telegram_id, full_name, username, tg_name, now, now),
        )
        self._conn.commit()

    def add_by_admin(self, telegram_id: int, full_name: str, decided_by: int) -> None:
        now = _now()
        self._conn.execute(
            """
            INSERT INTO users (telegram_id, full_name, status, role, source,
                               decided_at, decided_by, updated_at)
            VALUES (?, ?, 'active', 'employee', 'admin', ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                full_name=excluded.full_name,
                status='active',
                source='admin',
                decided_at=excluded.decided_at,
                decided_by=excluded.decided_by,
                updated_at=excluded.updated_at
            """,
            (telegram_id, full_name, now, decided_by, now),
        )
        self._conn.commit()

    def set_status(self, telegram_id: int, status: str, decided_by: int) -> None:
        now = _now()
        self._conn.execute(
            "UPDATE users SET status=?, decided_by=?, decided_at=?, updated_at=? "
            "WHERE telegram_id=?",
            (status, decided_by, now, now, telegram_id),
        )
        self._conn.commit()

    def set_role(self, telegram_id: int, role: str) -> None:
        self._conn.execute(
            "UPDATE users SET role=?, updated_at=? WHERE telegram_id=?",
            (role, _now(), telegram_id),
        )
        self._conn.commit()

    def touch_identity(
        self, telegram_id: int, username: str | None, tg_name: str | None
    ) -> None:
        self._conn.execute(
            "UPDATE users SET username=?, tg_name=?, updated_at=? WHERE telegram_id=?",
            (username, tg_name, _now(), telegram_id),
        )
        self._conn.commit()

    def upsert_active(
        self,
        telegram_id: int,
        full_name: str = "",
        role: str = "employee",
        source: str = "admin",
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO users (telegram_id, full_name, status, role, source, updated_at)
            VALUES (?, ?, 'active', ?, ?, ?)
            ON CONFLICT(telegram_id) DO NOTHING
            """,
            (telegram_id, full_name, role, source, _now()),
        )
        self._conn.commit()

    def promote_super(self, telegram_id: int, full_name: str = "") -> None:
        now = _now()
        self._conn.execute(
            """
            INSERT INTO users (telegram_id, full_name, status, role, source, updated_at)
            VALUES (?, ?, 'active', 'super_admin', 'secret', ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                status='active',
                role='super_admin',
                updated_at=excluded.updated_at
            """,
            (telegram_id, full_name, now),
        )
        self._conn.commit()
