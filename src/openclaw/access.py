"""Role resolution and permission checks (pure logic, no DB/Telegram)."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # avoid importing storage (and sqlite) at runtime
    from .storage.users import UserRow


class Role(str, Enum):
    NONE = "none"
    PENDING = "pending"
    DENIED = "denied"
    EMPLOYEE = "employee"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


def parse_admin_ids(raw: str | None) -> set[int]:
    """Parse a comma-separated env value into a set of ints, ignoring junk."""
    if not raw:
        return set()
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        try:
            ids.add(int(part))
        except ValueError:
            continue
    return ids


def resolve_role(
    user_row: "UserRow | None", telegram_id: int, env_admin_ids: set[int]
) -> Role:
    """Resolve the effective role. Env admins are always super (even with no row)."""
    if telegram_id in env_admin_ids:
        return Role.SUPER_ADMIN
    if user_row is None:
        return Role.NONE
    if user_row.status == "denied":
        return Role.DENIED
    if user_row.status == "pending":
        return Role.PENDING
    return Role(user_row.role)


def can_use_bot(role: Role) -> bool:
    return role in (Role.EMPLOYEE, Role.ADMIN, Role.SUPER_ADMIN)


def can_manage_access(role: Role) -> bool:
    return role in (Role.ADMIN, Role.SUPER_ADMIN)


def can_manage_admins(role: Role) -> bool:
    return role is Role.SUPER_ADMIN
