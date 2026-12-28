from concurrent.futures import ThreadPoolExecutor

import pytest
import sqlalchemy as sa
from conftest import needs_postgres
from dbtools import empty_database

from trusttrace.db import tables as t
from trusttrace.db.engine import migrate
from trusttrace.db.records import append_to_ledger, audit, read_audit, read_ledger


def test_ledger_survives_storage_and_verifies(db):
    payloads = [{"n": 1, "score": 0.1 + 0.2, "name": "Zoë"}, {"b": 1.0, "a": [None, True, 1e-9]}, {}]
    with db.begin() as conn:
        for p in payloads:
            append_to_ledger(conn, p)
    with db.connect() as conn:
        ledger = read_ledger(conn)
    assert [e.payload for e in ledger.entries] == payloads
    assert ledger.verify() == (True, "3 entries verified")


@pytest.mark.parametrize("table", [t.ledger_entries, t.audit_log], ids=lambda x: x.name)
@pytest.mark.parametrize("change", ["update", "delete"])
def test_database_refuses_to_rewrite_history(db, table, change):
    with db.begin() as conn:
        append_to_ledger(conn, {"n": 1})
        audit(conn, "ana", "login")
    statement = sa.delete(table) if change == "delete" else sa.update(table).values(
        {"hash": "x"} if table is t.ledger_entries else {"actor": "x"})
    with pytest.raises(sa.exc.DBAPIError, match="append-only"), db.begin() as conn:
        conn.execute(statement)


def test_change_made_behind_the_trigger_is_still_detected(db):
    """An administrator can remove the trigger. The hash chain is the second line of defence."""
    with db.begin() as conn:
        for n in range(3):
            append_to_ledger(conn, {"n": n})
        if db.dialect.name == "postgresql":
            conn.execute(sa.text("ALTER TABLE ledger_entries DISABLE TRIGGER USER"))
        else:
            conn.execute(sa.text("DROP TRIGGER ledger_entries_update"))
        conn.execute(sa.update(t.ledger_entries).where(t.ledger_entries.c.seq == 2).values(payload={"n": 99}))
        assert read_ledger(conn).verify() == (False, "chain breaks at entry 2")


@needs_postgres
def test_many_people_recording_at_once_never_fork_the_chain(tmp_path):
    with empty_database("postgres", tmp_path) as engine:
        migrate(engine)

        def record(n: int) -> None:
            with engine.begin() as conn:
                append_to_ledger(conn, {"n": n}, attempts=50)

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(record, range(40)))
        with engine.connect() as conn:
            ledger = read_ledger(conn)
        assert ledger.verify()[0] and sorted(e.payload["n"] for e in ledger.entries) == list(range(40))


def test_audit_pages_newest_first(db):
    with db.begin() as conn:
        for n in range(5):
            audit(conn, "ana", "view", str(n), page=n)
        first = read_audit(conn, limit=2)
        second = read_audit(conn, limit=2, before=first[-1]["id"])
    assert [r["target"] for r in first + second] == ["4", "3", "2", "1"]
    assert first[0]["detail"] == {"page": 4}
