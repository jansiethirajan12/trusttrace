"""Who may log in and what each role may do."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock

import sqlalchemy as sa

from ..db import tables as t
from ..db.records import audit
from ..settings import Settings
from .secrets import check_password, hash_password, make_token, read_token

ROLES: dict[str, frozenset[str]] = {
    "viewer": frozenset({"view"}),
    "analyst": frozenset({"view", "simulate", "record"}),
    "admin": frozenset({"view", "simulate", "record", "manage"}),
}
MIN_PASSWORD, MAX_PASSWORD = 12, 200
MAX_FAILURES, LOCK_WINDOW = 5, timedelta(minutes=15)
USERNAME = re.compile(r"[a-z0-9][a-z0-9._-]{1,39}")

_unknown_user_hash = hash_password("not a real account")
_one_at_a_time = Lock()


class AccountError(ValueError):
    pass


class TooManyFailures(Exception):
    pass


@dataclass(frozen=True)
class Account:
    username: str
    role: str
    active: bool

    def may(self, capability: str) -> bool:
        return self.active and capability in ROLES[self.role]


def _row(conn: sa.Connection, username: str) -> sa.Row | None:
    return conn.execute(sa.select(t.users).where(t.users.c.username == username)).first()


def _checked_password(password: str) -> str:
    if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise AccountError(f"a password needs {MIN_PASSWORD} to {MAX_PASSWORD} characters")
    return hash_password(password)


def create_account(conn: sa.Connection, username: str, password: str, role: str, by: str) -> Account:
    if not USERNAME.fullmatch(username):
        raise AccountError("a username needs 2 to 40 characters: a-z, 0-9, dot, dash or underscore")
    if role not in ROLES:
        raise AccountError(f"a role must be one of {', '.join(ROLES)}")
    hashed = _checked_password(password)
    if _row(conn, username):
        raise AccountError(f"{username} already exists")
    conn.execute(sa.insert(t.users).values(username=username, password_hash=hashed, role=role, active=True,
                                           token_version=1, created_at=datetime.now(UTC)))
    audit(conn, by, "user.created", username, role=role)
    return Account(username, role, True)


def list_accounts(conn: sa.Connection) -> list[Account]:
    return [Account(r.username, r.role, r.active) for r in conn.execute(sa.select(t.users).order_by(t.users.c.username))]


def change_account(conn: sa.Connection, username: str, by: str, role: str | None = None, active: bool | None = None,
                   password: str | None = None) -> Account:
    # Lock all administrators first, so two of them cannot remove each other at the same moment
    admins = set(conn.scalars(sa.select(t.users.c.username).where(t.users.c.role == "admin", t.users.c.active)
                              .order_by(t.users.c.username).with_for_update()))
    row = _row(conn, username)
    if row is None:
        raise AccountError(f"no such user: {username}")
    if role is not None and role not in ROLES:
        raise AccountError(f"a role must be one of {', '.join(ROLES)}")
    loses_admin = (role is not None and role != "admin") or active is False
    if loses_admin and admins == {username}:
        raise AccountError("the last administrator cannot be removed")
    changes: dict = {}
    if role is not None:
        changes["role"] = role
    if active is not None:
        changes["active"] = active
    if password is not None:
        changes["password_hash"] = _checked_password(password)
    if active is False or password is not None:
        changes["token_version"] = row.token_version + 1  # logs the user out everywhere
    if changes:
        conn.execute(sa.update(t.users).where(t.users.c.username == username).values(changes))
        # The audit log says THAT the password changed, never what it is
        audit(conn, by, "user.changed", username, changed=sorted(set(changes) - {"token_version"}), role=role,
              active=active)
    row = _row(conn, username)
    return Account(row.username, row.role, row.active)


def _failures(conn: sa.Connection, username: str) -> int:
    a = t.audit_log.c
    return conn.scalar(sa.select(sa.func.count()).where(
        a.action == "login", a.actor == username, a.outcome == "failed", a.at > datetime.now(UTC) - LOCK_WINDOW))


def log_in(engine: sa.Engine, username: str, password: str, address: str, settings: Settings) -> str | None:
    """Returns a token, or None. Every attempt is audited, including failed ones."""
    username = username.strip().lower()
    known_shape = username if USERNAME.fullmatch(username) else "(invalid)"  # people sometimes type a password here
    with engine.begin() as conn:
        locked, row = _failures(conn, known_shape) >= MAX_FAILURES, _row(conn, username)
    if locked:
        raise TooManyFailures
    # Unknown users cost the same time as known ones; otherwise the delay would reveal which names exist
    correct = check_password(password[:MAX_PASSWORD + 1], row.password_hash if row else _unknown_user_hash)
    success = bool(row and row.active and correct)
    # Checking a password is slow, so many attempts sent at once all get this far. From here on they go one at a time and
    # count again. Whoever comes too late learns nothing, not even that the password was right
    with _one_at_a_time, engine.begin() as conn:
        if conn.dialect.name == "postgresql":  # the same rule if several API processes share a database
            conn.execute(sa.select(sa.func.pg_advisory_xact_lock(sa.func.hashtextextended(f"login {known_shape}", 0))))
        if _failures(conn, known_shape) >= MAX_FAILURES:
            raise TooManyFailures
        audit(conn, known_shape, "login", outcome="ok" if success else "failed", address=address)
    return make_token(row.username, row.token_version, settings) if success else None


def log_out(conn: sa.Connection, username: str) -> None:
    """Ends every login of this account, here and elsewhere. A copied token is worth nothing from now on."""
    conn.execute(sa.update(t.users).where(t.users.c.username == username).values(token_version=t.users.c.token_version + 1))
    audit(conn, username, "logout", username)


def account_from_token(conn: sa.Connection, token: str, settings: Settings) -> Account | None:
    claims = read_token(token, settings)
    row = _row(conn, claims[0]) if claims else None
    if row is None or not row.active or row.token_version != claims[1]:
        return None
    return Account(row.username, row.role, row.active)
