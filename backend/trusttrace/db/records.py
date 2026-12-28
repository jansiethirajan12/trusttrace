"""The two append-only records: the evidence ledger (what we concluded) and the audit log (who did what)."""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa

from ..ledger.chain import Entry, Ledger
from . import tables as t


def read_ledger(conn: sa.Connection) -> Ledger:
    rows = conn.execute(sa.select(t.ledger_entries).order_by(t.ledger_entries.c.seq)).mappings()
    return Ledger([Entry(**r) for r in rows])


def append_to_ledger(conn: sa.Connection, payload: dict, attempts: int = 10) -> Entry:
    """Add one entry after the current last one.

    Two people may record at the same moment and both pick the same number. The database accepts only one of them;
    the other sees the new last entry and tries again. So the chain can never fork.
    """
    last = sa.select(t.ledger_entries).order_by(t.ledger_entries.c.seq.desc()).limit(1)
    for _ in range(attempts):
        row = conn.execute(last).mappings().first()
        entry = Ledger([Entry(**row)] if row else []).append(payload, datetime.now(UTC).isoformat())
        try:
            with conn.begin_nested():
                conn.execute(sa.insert(t.ledger_entries).values(
                    seq=entry.seq, recorded_at=entry.recorded_at, payload=entry.payload,
                    previous=entry.previous, hash=entry.hash))
            return entry
        except sa.exc.IntegrityError:
            continue
    raise RuntimeError("the ledger is too busy, try again")


def audit(conn: sa.Connection, actor: str, action: str, target: str = "", outcome: str = "ok", **detail) -> None:
    conn.execute(sa.insert(t.audit_log).values(
        at=datetime.now(UTC), actor=actor, action=action, target=target, outcome=outcome, detail=detail))


def read_audit(conn: sa.Connection, limit: int = 100, before: int | None = None) -> list[dict]:
    """Newest first. `before` continues from the last id of the previous page."""
    query = sa.select(t.audit_log).order_by(t.audit_log.c.id.desc()).limit(limit)
    if before is not None:
        query = query.where(t.audit_log.c.id < before)
    return [dict(r) for r in conn.execute(query).mappings()]
