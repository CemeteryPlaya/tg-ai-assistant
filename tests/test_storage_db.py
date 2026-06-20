from pathlib import Path

from openclaw.storage.db import connect

EXPECTED_COLUMNS = {
    "telegram_id",
    "full_name",
    "username",
    "tg_name",
    "status",
    "role",
    "source",
    "requested_at",
    "decided_at",
    "decided_by",
    "updated_at",
}


def test_schema_creates_users_table(tmp_path: Path):
    conn = connect(tmp_path / "db.sqlite")
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
    ).fetchall()
    assert len(tables) == 1

    cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    assert EXPECTED_COLUMNS <= cols


def test_connect_is_idempotent(tmp_path: Path):
    path = tmp_path / "db.sqlite"
    connect(path).close()
    # Re-opening the same file must not fail on CREATE TABLE.
    conn = connect(path)
    assert conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"] == 0
