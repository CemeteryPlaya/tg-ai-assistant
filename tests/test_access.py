from types import SimpleNamespace

from openclaw.access import (
    Role,
    can_manage_access,
    can_manage_admins,
    can_use_bot,
    parse_admin_ids,
    resolve_role,
)


def _row(status: str, role: str):
    return SimpleNamespace(status=status, role=role)


def test_parse_admin_ids():
    assert parse_admin_ids("1, 2 ,3") == {1, 2, 3}
    assert parse_admin_ids(None) == set()
    assert parse_admin_ids("") == set()
    assert parse_admin_ids("x,4") == {4}  # ignores non-ints


def test_env_super_overrides_even_without_row():
    assert resolve_role(None, 7, {7}) is Role.SUPER_ADMIN


def test_none_when_absent():
    assert resolve_role(None, 1, set()) is Role.NONE


def test_pending_and_denied():
    assert resolve_role(_row("pending", "employee"), 1, set()) is Role.PENDING
    assert resolve_role(_row("denied", "employee"), 1, set()) is Role.DENIED


def test_active_roles():
    assert resolve_role(_row("active", "employee"), 1, set()) is Role.EMPLOYEE
    assert resolve_role(_row("active", "admin"), 1, set()) is Role.ADMIN
    assert resolve_role(_row("active", "super_admin"), 1, set()) is Role.SUPER_ADMIN


def test_permission_helpers():
    assert can_use_bot(Role.PENDING) is False
    assert can_use_bot(Role.EMPLOYEE) is True
    assert can_manage_access(Role.EMPLOYEE) is False
    assert can_manage_access(Role.ADMIN) is True
    assert can_manage_admins(Role.ADMIN) is False
    assert can_manage_admins(Role.SUPER_ADMIN) is True
