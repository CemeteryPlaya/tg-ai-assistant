from pathlib import Path

import pytest

from openclaw.storage.db import connect
from openclaw.storage.users import UserStore


@pytest.fixture
def store(tmp_path: Path) -> UserStore:
    return UserStore(connect(tmp_path / "db.sqlite"))


def test_create_request_then_get(store: UserStore):
    store.create_request(1, "Иван", "ivan", "Иван И")
    row = store.get(1)
    assert row is not None
    assert row.status == "pending"
    assert row.role == "employee"
    assert row.source == "self"
    assert row.full_name == "Иван"
    assert row.username == "ivan"
    assert row.requested_at is not None


def test_get_missing_returns_none(store: UserStore):
    assert store.get(999) is None


def test_approve_sets_active(store: UserStore):
    store.create_request(1, "Иван", None, None)
    store.set_status(1, "active", decided_by=99)
    row = store.get(1)
    assert row.status == "active"
    assert row.decided_by == 99
    assert row.decided_at is not None


def test_deny_sets_denied(store: UserStore):
    store.create_request(1, "Иван", None, None)
    store.set_status(1, "denied", decided_by=99)
    assert store.get(1).status == "denied"


def test_add_by_admin(store: UserStore):
    store.add_by_admin(2, "Пётр", decided_by=99)
    row = store.get(2)
    assert row.status == "active"
    assert row.source == "admin"
    assert row.role == "employee"
    assert row.full_name == "Пётр"


def test_set_role_and_list_admins(store: UserStore):
    store.add_by_admin(2, "Пётр", decided_by=99)
    store.add_by_admin(3, "Анна", decided_by=99)
    store.set_role(2, "admin")
    admin_ids = {a.telegram_id for a in store.list_admins()}
    assert admin_ids == {2}


def test_touch_identity_updates(store: UserStore):
    store.add_by_admin(2, "Пётр", decided_by=99)
    store.touch_identity(2, "petr", "Пётр П")
    assert store.get(2).username == "petr"
    assert store.get(2).tg_name == "Пётр П"


def test_touch_identity_noop_when_absent(store: UserStore):
    store.touch_identity(404, "ghost", "Ghost")
    assert store.get(404) is None


def test_upsert_active_idempotent(store: UserStore):
    store.upsert_active(3)
    store.upsert_active(3)
    rows = store.list_all()
    assert len(rows) == 1
    assert rows[0].status == "active"


def test_promote_super(store: UserStore):
    store.promote_super(4)
    row = store.get(4)
    assert row.role == "super_admin"
    assert row.status == "active"


def test_list_by_status(store: UserStore):
    store.create_request(1, "Иван", None, None)
    store.add_by_admin(2, "Пётр", decided_by=99)
    pending = store.list_by_status("pending")
    assert [r.telegram_id for r in pending] == [1]
