"""The enterprise register: what may be stored, connected and changed. Runs on SQLite and PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from conftest import needs_postgres
from dbtools import empty_database

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance import tables as t
from trusttrace.governance.bank import ID, TODAY, seed_bank
from trusttrace.governance.model import KINDS, RELATIONS, Refused

WHY = "because of a test"
RISK = {"category": "cloud", "cause": "a", "event": "b", "impact": "c"}


@pytest.fixture
def bank(db):
    with db.begin() as conn:
        seed_bank(conn)
    return db


@pytest.fixture(scope="module", params=["sqlite", pytest.param("postgres", marks=needs_postgres)])
def unchanged(request, tmp_path_factory):
    """One bank for all tests in which every change is refused. It also holds a second organisation."""
    with empty_database(request.param, tmp_path_factory.mktemp("db")) as engine:
        migrate(engine)
        with engine.begin() as conn:
            seed_bank(conn)
            second_organisation(conn)
        yield engine


def add_risk(conn, id="risk:new-one", org=ID):
    store.create(conn, org, "sam", "risk", id, "New one", RISK, WHY)


def second_organisation(conn):
    conn.execute(sa.insert(t.organisations).values(id="other-bank", name="Other Bank", about="also fictional"))
    store.create(
        conn,
        "other-bank",
        "sam",
        "application",
        "app:elsewhere",
        "Elsewhere",
        {"purpose": "x", "criticality": "low", "data_class": "public", "hosting": "public-cloud"},
        WHY,
    )


def test_a_record_that_is_refused_halfway_leaves_nothing_behind(bank):
    with pytest.raises(RuntimeError), bank.begin() as conn:
        add_risk(conn)
        raise RuntimeError
    with bank.connect() as conn:
        assert "risk:new-one" not in store.load(conn, ID).records


def test_all_ten_kinds_come_back_as_they_were_stored(bank):
    with bank.connect() as conn:
        r = store.load(conn, ID)
    assert {k: len(r.of(k)) for k in KINDS} == {
        "identity": 18,
        "application": 7,
        "service": 3,
        "third-party": 4,
        "project": 2,
        "risk": 7,
        "control": 7,
        "evidence": 6,
        "issue": 2,
        "exception": 2,
    }
    assert r.records["exception:shared-admin-account"]["expires"] == date(2026, 11, 15)
    assert {x["type"] for x in r.of("identity")} == set(KINDS["identity"].fields[0].options)  # every type occurs


def test_every_kind_takes_part_in_a_connection_and_python_and_database_know_the_same_ones(bank):
    assert {k for r in RELATIONS for k in (r.source, r.target)} == set(KINDS)
    with bank.connect() as conn:
        stored = {tuple(r) for r in conn.execute(sa.select(t.relation_types))}
    assert stored == {(r.name, r.source, r.target) for r in RELATIONS}


# --- the database itself refuses, even if Python is bypassed ---


def link(**changed):
    return sa.insert(t.links).values(
        **{
            "org": ID,
            "relation": "supports",
            "source": "app:report-archive",
            "source_kind": "application",
            "since": TODAY,
            "note": "",
            "target": "service:daily-settlement",
            "target_kind": "service",
            "basis": "declared",
            **changed,
        }
    )


def test_the_connection_used_by_the_next_test_would_be_accepted(bank):
    with bank.begin() as conn:
        conn.execute(link())


@pytest.mark.parametrize(
    "wrong",
    [
        {"relation": "mitigates"},  # an application cannot reduce a service
        {"relation": "invented"},
        {"target": "service:unknown"},
        {"target": "app:core-ledger"},
        {"target": "app:core-ledger", "target_kind": "application"},
        {"org": "other-bank"},
        {"basis": "certain"},
        {"until": TODAY - timedelta(days=1)},
    ],
    ids=str,
)
def test_the_database_refuses_impossible_connections(unchanged, wrong):
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        conn.execute(link(**wrong))


def test_no_connection_crosses_organisations(bank):
    with bank.begin() as conn:
        second_organisation(conn)
        for source, org in (("app:elsewhere", ID), ("app:core-ledger", "other-bank")):
            with pytest.raises(store.Unknown):
                store.connect(conn, org, "sam", source, "supports", "service:daily-settlement", WHY)
        assert list(store.load(conn, "other-bank").records) == ["app:elsewhere"]
        assert "app:elsewhere" not in store.load(conn, ID).records


@pytest.mark.parametrize(("kind", "field"), [(k.name, f.name) for k in KINDS.values() for f in k.fields if f.type == "choice"])
def test_the_database_refuses_values_outside_the_list(unchanged, kind, field):
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        conn.execute(sa.update(t.details[kind]).values(**{field: "invented"}))


@pytest.mark.parametrize(
    "statement",
    [
        sa.update(t.records).where(t.records.c.kind == "risk").values(status="production"),  # a status of another kind
        sa.update(t.records).where(t.records.c.id == "risk:release-error").values(kind="issue"),
        sa.update(t.details["exception"]).values(approved_by="human:sofia-lind", requested_by="human:sofia-lind"),
        sa.update(t.details["exception"]).values(approved_by="app:core-ledger"),
        sa.update(t.ownerships).values(approved_by=t.ownerships.c.owner),
    ],
    ids=["status", "kind", "self-approval", "approver", "owner"],
)
def test_the_database_refuses_contradictions(unchanged, statement):
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        conn.execute(statement)


@pytest.mark.parametrize(
    "statement", [sa.update(t.history).values(by="somebody else"), sa.delete(t.history)], ids=["edit", "delete"]
)
def test_the_history_cannot_be_rewritten(unchanged, statement):
    with pytest.raises(sa.exc.DBAPIError, match="append-only"), unchanged.begin() as conn:
        conn.execute(statement)


# --- creating and changing ---


def test_a_new_record_starts_at_the_beginning_and_has_a_history(bank):
    with bank.begin() as conn:
        add_risk(conn)
        r, past = store.load(conn, ID).records["risk:new-one"], store.history(conn, ID, "risk:new-one")
    assert (r.status, r.version, {k: v for k, v in r.values.items() if v}) == ("identified", 1, RISK)
    assert [(h["by"], h["action"], h["reason"], h["before"]) for h in past] == [("sam", "created", WHY, {})]


@pytest.mark.parametrize(
    ("kind", "id", "values", "why"),
    [
        ("risk", "risk:x1", {**RISK, "category": "bad"}, "must be one of"),
        ("risk", "risk:x1", {"category": "cloud"}, "is needed"),
        ("risk", "risk:x1", {**RISK, "score": 5}, "no field score"),
        ("risk", "risk:x1", {**RISK, "cause": "  "}, "is needed"),
        ("risk", "app:x1", RISK, "must look like risk:"),
        ("risk", "risk:Bad Id", RISK, "must look like"),
        ("risk", "risk:x1", {**RISK, "cause": "x" * 2001}, "at most"),
        ("risk", "risk:x1", {**RISK, "cause": 5}, "must be text"),
        ("nothing", "risk:x1", {}, "a kind must be"),
        ("identity", "human:x1", {"type": "ai-agent", "purpose": "x", "privileged": False}, "must look like agent:"),
        ("identity", "agent:x1", {"type": "ai-agent", "purpose": "x", "privileged": "no"}, "true or false"),
        (
            "evidence",
            "evidence:x1",
            {"description": "x", "period_start": "2026-02-01", "period_end": "2026-01-01"},
            "ends before",
        ),
        (
            "evidence",
            "evidence:x1",
            {"description": "x", "period_end": "2026-02-01", "valid_until": "2026-03-01"},
            "result of a decision",
        ),
        ("evidence", "evidence:x1", {"description": "x", "period_end": "soon"}, "must be a date"),
        ("evidence", "evidence:x1", {"description": "x", "remark": "looks fine"}, "result of a decision"),
        (
            "exception",
            "exception:x1",
            {
                "justification": "x",
                "expires": "2027-01-01",
                "requested_by": "human:sofia-lind",
                "approved_by": "human:amara-diallo",
            },
            "result of a decision",
        ),
        (
            "exception",
            "exception:x1",
            {"justification": "x", "expires": "2027-01-01", "requested_by": "app:core-ledger"},
            "must be a person",
        ),
    ],
)
def test_wrong_records_are_refused_with_a_reason(unchanged, kind, id, values, why):
    with pytest.raises(Refused, match=why), unchanged.begin() as conn:
        store.create(conn, ID, "sam", kind, id, "X", values, WHY)


def test_a_change_keeps_before_and_after(bank):
    with bank.begin() as conn:
        store.change(
            conn, ID, "sam", "app:core-ledger", 1, {"recovery": "1-day", "hosting": "own-data-centre"}, WHY, "Ledger"
        )
        r = store.load(conn, ID).records["app:core-ledger"]
        newest = store.history(conn, ID, "app:core-ledger")[0]
    assert (r.name, r["recovery"], r.version) == ("Ledger", "1-day", 2)
    assert newest["before"] == {"recovery": None, "name": "Core Ledger"}  # the unchanged field is not listed
    assert newest["after"] == {"recovery": "1-day", "name": "Ledger"}


def test_a_change_based_on_an_old_version_is_refused(bank):
    with bank.begin() as conn:
        store.change(conn, ID, "ana", "app:core-ledger", 1, {"recovery": "1-day"}, WHY)
    with pytest.raises(store.Conflict), bank.begin() as conn:
        store.change(conn, ID, "ben", "app:core-ledger", 1, {"recovery": "1-week"}, WHY)
    with bank.connect() as conn:
        assert store.load(conn, ID).records["app:core-ledger"]["recovery"] == "1-day"
        assert [h["by"] for h in store.history(conn, ID, "app:core-ledger") if h["action"] == "changed"] == ["ana"]


@pytest.mark.parametrize(
    ("id", "values", "why"),
    [
        ("app:core-ledger", {"criticality": "critical"}, "nothing would change"),
        ("app:core-ledger", {"criticality": "high"}, "only by a request"),
        ("app:core-ledger", {"status": "retired"}, "no field"),
        ("exception:agent-without-limits", {"approved_by": "human:jonas-feld"}, "result of a decision"),
        ("evidence:access-review-q3", {"period_end": "2026-06-01"}, "ends before"),  # contradicts the stored beginning
        ("human:priya-nair", {"type": "ai-agent"}, "must look like agent:"),
    ],
)
def test_wrong_changes_are_refused(unchanged, id, values, why):
    with pytest.raises(Refused, match=why), unchanged.begin() as conn:
        store.change(conn, ID, "sam", id, 1, values, WHY)


def test_every_change_needs_a_reason(unchanged):
    with unchanged.begin() as conn:
        for attempt in (
            lambda: add_risk_without_reason(conn),
            lambda: store.change(conn, ID, "x", "app:core-ledger", 1, {}, " "),
            lambda: store.disconnect(conn, ID, "x", 1, ""),
            lambda: store.connect(conn, ID, "x", "app:report-archive", "supports", "service:daily-settlement", ""),
        ):
            with pytest.raises(Refused, match="say why"):
                attempt()


def add_risk_without_reason(conn):
    store.create(conn, ID, "x", "risk", "risk:x1", "X", RISK, "")


# --- connecting ---


def test_a_connection_ends_but_is_not_forgotten(bank):
    with bank.begin() as conn:
        store.connect(conn, ID, "sam", "app:report-archive", "supports", "service:daily-settlement", WHY)
        with pytest.raises(store.Conflict):
            store.connect(conn, ID, "sam", "app:report-archive", "supports", "service:daily-settlement", WHY)
        made = store.load(conn, ID).links[-1]
        store.disconnect(conn, ID, "ana", made.id, "was a mistake")
        with pytest.raises(store.Conflict):
            store.disconnect(conn, ID, "ana", made.id, "again")
        assert made.id not in {x.id for x in store.load(conn, ID).links}
        for id in ("app:report-archive", "service:daily-settlement"):  # both ends remember it
            assert [h["action"] for h in store.history(conn, ID, id)][:2] == ["disconnected", "connected"]
        store.connect(conn, ID, "sam", "app:report-archive", "supports", "service:daily-settlement", "it does after all")


def test_impossible_connections_are_explained(bank):
    with bank.begin() as conn:
        with pytest.raises(Refused, match="cannot connect evidence and business service"):
            store.connect(conn, ID, "x", "evidence:proof-sheet-nov", "shows", "service:daily-settlement", WHY)
        with pytest.raises(Refused, match="itself"):
            store.connect(conn, ID, "x", "app:core-ledger", "needs", "app:core-ledger", WHY)
        with pytest.raises(Refused, match="future"):
            store.connect(conn, ID, "x", "app:core-ledger", "needs", "app:report-archive", WHY, since=TODAY + timedelta(days=1))


# --- ownership over time ---


def test_who_was_responsible_then(unchanged):
    with unchanged.connect() as conn:
        r = store.load(conn, ID)
    who = {
        day: r.owner("app:core-ledger", "technical", day)
        for day in (date(2025, 12, 31), date(2026, 1, 1), date(2026, 7, 31), date(2026, 8, 1), TODAY)
    }
    nora, henrik = "human:nora-aziz", "human:henrik-solberg"
    assert list(who.values()) == [None, nora, nora, henrik, henrik]


@pytest.mark.parametrize(
    ("record", "role", "owner", "since", "why"),
    [
        ("app:core-ledger", "technical", "svc:payments-hub", None, "only an employee"),
        ("app:core-ledger", "technical", "agent:customer-assist", None, "only an employee"),
        ("app:core-ledger", "technical", "human:oliver-kent", None, "only an employee"),
        ("app:core-ledger", "technical", "app:fraud-screen", None, "only an employee"),
        ("app:core-ledger", "technical", "human:nora-aziz", None, "not active"),
        ("app:core-ledger", "technical", "human:henrik-solberg", None, "already has this role"),
        ("app:core-ledger", "risk", "human:priya-nair", None, "these roles"),
        ("app:core-ledger", "technical", "human:priya-nair", date(2026, 8, 1), "later day"),
        ("app:core-ledger", "technical", "human:priya-nair", TODAY + timedelta(days=1), "future"),
        ("human:priya-nair", "accountable", "human:priya-nair", None, "themselves"),
    ],
)
def test_impossible_owners_are_refused(unchanged, record, role, owner, since, why):
    with pytest.raises(Refused, match=why), unchanged.begin() as conn:
        store.give_ownership(conn, ID, "sam", record, role, owner, WHY, since=since)


def test_a_transfer_can_be_dated_back(bank):
    """Somebody took over in October, and the register hears of it in December."""
    ledger, october = ("app:core-ledger", "technical"), date(2026, 10, 1)
    with bank.begin() as conn:
        store.give_ownership(conn, ID, "sam", *ledger, "human:priya-nair", WHY, since=october)
        r = store.load(conn, ID)
    days = (october - timedelta(days=1), october, TODAY)
    assert [r.owner(*ledger, day) for day in days] == ["human:henrik-solberg", "human:priya-nair", "human:priya-nair"]


def test_two_transfers_at_the_same_moment_leave_one_owner(bank):
    def transfer(owner):
        try:
            with bank.begin() as conn:
                store.give_ownership(conn, ID, "sam", "app:core-ledger", "technical", owner, WHY)
            return "done"
        except (store.Conflict, Refused, sa.exc.OperationalError):  # SQLite answers that it is busy
            return "refused"

    with ThreadPoolExecutor(2) as pool:
        results = sorted(pool.map(transfer, ["human:priya-nair", "human:marek-dvorak"]))
    assert results == ["done", "refused"]
    with bank.connect() as conn:
        r = store.load(conn, ID)
    periods = [o for o in r.owners if (o.record, o.role) == ("app:core-ledger", "technical")]
    assert [a.until for a in periods] == [b.since for b in periods[1:]] + [None]  # no gap and no overlap


def test_the_register_can_be_read_while_others_add_to_it(bank):
    if bank.dialect.name == "sqlite":
        pytest.skip("SQLite lets nobody read and write at the same moment")

    def write(n):
        with bank.begin() as conn:
            add_risk(conn, f"risk:many-{n}")
            store.connect(conn, ID, "sam", f"risk:many-{n}", "affects", "app:core-ledger", WHY)

    def read(_):
        with bank.connect() as conn:
            r = store.load(conn, ID)
        return all(x.source in r.records and x.target in r.records for x in r.links)

    with ThreadPoolExecutor(6) as pool:
        writing = [pool.submit(write, n) for n in range(40)]
        assert all(pool.map(read, range(40)))
        for w in writing:
            w.result()
