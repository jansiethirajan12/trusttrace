"""Reads and changes governance records. Every change leaves a line in the history, in the same transaction."""

from __future__ import annotations

from datetime import UTC, date, datetime

import sqlalchemy as sa

from . import tables as t
from .applications import tables as at
from .applications.model import FREE, LOCKED, GovRequest
from .controls import tables as ct
from .controls.model import ControlTest
from .model import (
    ACCOUNTABLE,
    KINDS,
    NAME_LIMIT,
    PEOPLE,
    RELATION,
    TEXT_LIMIT,
    Link,
    Organisation,
    Ownership,
    Record,
    Refused,
    Register,
    check_dates,
    checked_id,
    checked_values,
)

LINE_BY_REQUEST = "a line manager decides about access, so a change needs the agreement of a second person. Ask for it instead"


class Unknown(LookupError):
    """There is no such organisation or record."""


class Conflict(RuntimeError):
    """Somebody else was faster, or it exists already."""


# --- reading ---------------------------------------------------------------


def organisations(conn: sa.Connection) -> list[Organisation]:
    return [Organisation(**r) for r in conn.execute(sa.select(t.organisations).order_by(t.organisations.c.name)).mappings()]


def organisation(conn: sa.Connection, org: str) -> Organisation:
    row = conn.execute(sa.select(t.organisations).where(t.organisations.c.id == org)).mappings().first()
    if row is None:
        raise Unknown(f"no organisation called {org}")
    return Organisation(**row)


def load(conn: sa.Connection, org: str) -> Register:
    """Connections are read before the records they name. So a record that is added at this very moment can be missing only
    together with its connections, and no connection leads to something unknown."""
    about = organisation(conn, org)
    c, o = t.links.c, t.ownerships.c
    links = tuple(
        Link(r.id, r.relation, r.source, r.target, r.basis, r.since, r.until, r.note)
        for r in conn.execute(sa.select(t.links).where(c.org == org, c.until.is_(None)).order_by(c.id)))
    owners = tuple(
        Ownership(r.record, r.role, r.owner, r.since, r.until, r.reason, r.approved_by)
        for r in conn.execute(sa.select(t.ownerships).where(o.org == org).order_by(o.record, o.role, o.since)))
    rows = conn.execute(sa.select(t.records).where(t.records.c.org == org).order_by(t.records.c.kind, t.records.c.name)).all()
    values = {}
    for kind, table in t.details.items():
        names = [f.name for f in KINDS[kind].fields]
        for r in conn.execute(sa.select(table).where(table.c.org == org)).mappings():
            values[r["id"]] = {n: r[n] for n in names}
    found = {r.id: Record(r.id, r.kind, r.name, r.status, values[r.id], r.version) for r in rows}
    return Register(about, found, links, owners, _tests(conn, org), _changes(conn, org))


def _changes(conn: sa.Connection, org: str) -> tuple[GovRequest, ...]:
    """What was changed about applications. Ratings and tests that are older do not know about it."""
    q = at.requests.c
    wanted = sa.select(at.requests).where(q.org == org, q.kind == "change", q.status == "done").order_by(q.id)
    return tuple(
        GovRequest(**{k: v for k, v in r.items() if k not in ("org", "affected")}, affected=tuple(r["affected"]))
        for r in conn.execute(wanted).mappings()
    )


def _tests(conn: sa.Connection, org: str) -> tuple[ControlTest, ...]:
    shown: dict[int, list[str]] = {}
    e = ct.test_evidence
    for x in conn.execute(sa.select(e).where(e.c.org == org).order_by(e.c.evidence)):
        shown.setdefault(x.test, []).append(x.evidence)
    rows = conn.execute(sa.select(ct.tests).where(ct.tests.c.org == org).order_by(ct.tests.c.id)).mappings()
    return tuple(
        ControlTest(**{k: v for k, v in r.items() if k != "org"}, evidence=tuple(shown.get(r["id"], ()))) for r in rows
    )


def history(conn: sa.Connection, org: str, id: str) -> list[dict]:
    h = t.history.c
    rows = conn.execute(sa.select(t.history).where(h.org == org, sa.or_(h.record == id, h.other == id)).order_by(h.id.desc()))
    return [dict(r) for r in rows.mappings()]


# --- changing --------------------------------------------------------------


def _note(
    conn, org: str, by: str, action: str, record: str, reason: str, before: dict, after: dict, other: str | None = None
) -> None:
    def plain(values: dict) -> dict:
        return {k: v.isoformat() if isinstance(v, date) else v for k, v in values.items()}

    conn.execute(
        sa.insert(t.history).values(
            org=org,
            record=record,
            other=other,
            at=datetime.now(UTC),
            by=by,
            action=action,
            reason=reason,
            before=plain(before),
            after=plain(after),
        )
    )


def _reason(text: str) -> str:
    if not text.strip() or len(text) > TEXT_LIMIT:
        raise Refused(f"say why, in at most {TEXT_LIMIT} characters")
    return text.strip()


def _name(text: str) -> str:
    if not text.strip() or len(text) > NAME_LIMIT:
        raise Refused(f"a name needs 1 to {NAME_LIMIT} characters")
    return text.strip()


def _row(conn, org: str, id: str) -> sa.Row:
    row = conn.execute(sa.select(t.records).where(t.records.c.org == org, t.records.c.id == id)).first()
    if row is None:
        raise Unknown(f"no record called {id}")
    return row


def lock(conn, org: str, id: str, kind: str) -> None:
    """Makes a second step about the same record wait until this one is finished, so it sees what was decided.

    A change that changes nothing, because that holds on every database. SQLite does not know SELECT ... FOR UPDATE.
    """
    c = t.records.c
    same = sa.update(t.records).where(c.org == org, c.id == id, c.kind == kind).values(version=c.version)
    if conn.execute(same).rowcount != 1:
        raise Unknown(f"no {kind} called {id}")


def _insert(conn, statement, problem: str):
    """A rule of the database that is broken by this row becomes an explanation. The rest of the transaction stays usable."""
    try:
        with conn.begin_nested():
            return conn.execute(statement)
    except sa.exc.IntegrityError:
        raise Conflict(problem) from None


def _check_people(conn, org: str, kind: str, values: dict) -> None:
    for f in KINDS[kind].fields:
        if f.type == "person" and values.get(f.name):
            person = _row(conn, org, values[f.name])
            if person.kind != "identity":
                raise Refused(f"'{f.label}' must be a person")


def create(
    conn: sa.Connection,
    org: str,
    by: str,
    kind: str,
    id: str,
    name: str,
    values: dict,
    reason: str,
    *,
    status: str | None = None,
    decisions: bool = False,
) -> None:
    """`status` and `decisions` are for loading existing records. A new record always starts at the beginning."""
    organisation(conn, org)
    if kind not in KINDS:
        raise Refused(f"a kind must be one of: {', '.join(KINDS)}")
    clean = checked_values(kind, values, decisions=decisions)
    checked_id(kind, id, clean)
    check_dates(kind, clean)
    _check_people(conn, org, kind, clean)
    name, reason, status = _name(name), _reason(reason), status or KINDS[kind].statuses[0]
    _insert(
        conn,
        sa.insert(t.records).values(org=org, id=id, kind=kind, name=name, status=status, version=1),
        f"{id} already exists",
    )
    conn.execute(sa.insert(t.details[kind]).values(org=org, id=id, kind=kind, **clean))
    _note(
        conn,
        org,
        by,
        "created",
        id,
        reason,
        {},
        {"name": name, "status": status, **{k: v for k, v in clean.items() if v is not None}},
    )


def change(
    conn: sa.Connection, org: str, by: str, id: str, version: int, values: dict, reason: str, name: str | None = None,
    *, moving: bool = False
) -> None:
    """Changes what a record says. Its status is the result of a process, so it cannot be changed here."""
    row = _row(conn, org, id)
    table, reason = t.details[row.kind], _reason(reason)
    if row.kind == "identity" and "department" in values and id.startswith("human:") and not moving:
        raise Refused("changing the department is a move. Plan it under Access Governance, so that the access is looked at too")
    if row.kind == "evidence" and row.status in ("submitted", "under-review", "accepted"):
        raise Refused("this evidence was handed in, so what it says stays as it is. Ask for new evidence instead")
    new = checked_values(row.kind, values, partly=True)
    old = dict(conn.execute(sa.select(table).where(table.c.org == org, table.c.id == id)).mappings().one())
    if row.kind == "identity" and "type" in new:
        checked_id(row.kind, id, new)
    check_dates(row.kind, {**old, **new})
    _check_people(conn, org, row.kind, new)
    if name is not None:
        new, old = {**new, "name": _name(name)}, {**old, "name": row.name}
    new = {k: v for k, v in new.items() if old[k] != v}
    if not new:
        raise Refused("nothing would change")
    if row.kind == "application" and row.status not in FREE and not moving and (held := [k for k in LOCKED if k in new]):
        label = next(f.label for f in KINDS["application"].fields if f.name == held[0])
        raise Refused(f"'{label}' was approved, so it changes only by a request. Plan the change under Application Governance")
    r = t.records.c
    done = conn.execute(
        sa.update(t.records)
        .where(r.org == org, r.id == id, r.version == version)
        .values(version=version + 1, name=new.get("name", row.name))
    )
    if done.rowcount != 1:
        raise Conflict("somebody changed this record in the meantime. Load it again, then decide")
    if details := {k: v for k, v in new.items() if k != "name"}:
        conn.execute(sa.update(table).where(table.c.org == org, table.c.id == id).values(**details))
    _note(conn, org, by, "changed", id, reason, {k: old[k] for k in new}, new)


def _check_line(conn, org: str, a: sa.Row, b: sa.Row) -> None:
    """One manager per person, and nobody is their own manager over a few corners."""
    d, c = t.details["identity"].c, t.links.c
    types = dict(conn.execute(sa.select(d.id, d.type).where(d.org == org, d.id.in_([a.id, b.id]))).all())
    if types[a.id] not in PEOPLE or types[b.id] not in ACCOUNTABLE:
        raise Refused("only people have a line manager, and the manager must be an employee or contractor")
    line = conn.execute(sa.select(c.source, c.target).where(c.org == org, c.relation == "reports-to", c.until.is_(None))).all()
    above = {x.source: x.target for x in line}
    if a.id in above:
        raise Refused(f"{a.name} already has a line manager. End that connection first")
    at = b.id
    while at := above.get(at):
        if at == a.id:
            raise Refused(f"{b.name} already reports to {a.name}, directly or through others")


def connect(
    conn: sa.Connection,
    org: str,
    by: str,
    source: str,
    relation: str,
    target: str,
    reason: str,
    *,
    basis: str = "declared",
    since: date | None = None,
    note: str = "",
    by_hand: bool = False,
) -> None:
    """`by_hand`: somebody enters it in the register. What needs the agreement of a second person is refused there."""
    a, b = _row(conn, org, source), _row(conn, org, target)
    if (relation, a.kind, b.kind) not in RELATION:
        raise Refused(f"'{relation}' cannot connect {KINDS[a.kind].label.lower()} and {KINDS[b.kind].label.lower()}")
    if source == target:
        raise Refused("a record cannot be connected to itself")
    if relation == "reports-to":
        if by_hand:
            raise Refused(LINE_BY_REQUEST)
        _check_line(conn, org, a, b)
    today, reason = organisation(conn, org).today(), _reason(reason)
    since = since or today
    if since > today:
        raise Refused("a connection cannot start in the future")
    _insert(
        conn,
        sa.insert(t.links).values(
            org=org,
            relation=relation,
            source=source,
            source_kind=a.kind,
            target=target,
            target_kind=b.kind,
            basis=basis,
            since=since,
            note=note,
        ),
        "this connection already exists",
    )
    _note(
        conn,
        org,
        by,
        "connected",
        source,
        reason,
        {},
        {"relation": relation, "target": target, "basis": basis, "since": since},
        target,
    )


def disconnect(conn: sa.Connection, org: str, by: str, link: int, reason: str, *, by_hand: bool = False) -> str:
    """The connection ends today. It is not deleted, so the past can still be explained. Returns the record it started from."""
    c, today, reason = t.links.c, organisation(conn, org).today(), _reason(reason)
    row = conn.execute(sa.select(t.links).where(c.org == org, c.id == link)).first()
    if row is None:
        raise Unknown(f"no connection {link}")
    if by_hand and row.relation == "reports-to":
        raise Refused(LINE_BY_REQUEST)
    done = conn.execute(sa.update(t.links).where(c.org == org, c.id == link, c.until.is_(None)).values(until=today))
    if done.rowcount != 1:
        raise Conflict("this connection has already ended")
    _note(
        conn,
        org,
        by,
        "disconnected",
        row.source,
        reason,
        {"relation": row.relation, "target": row.target},
        {"until": today},
        row.target,
    )
    return row.source


def give_ownership(
    conn: sa.Connection,
    org: str,
    by: str,
    record: str,
    role: str,
    owner: str,
    reason: str,
    *,
    since: date | None = None,
    approved_by: str | None = None,
    existing: bool = False,
) -> None:
    """Names the person responsible from one day on. Whoever was responsible before stays on record.

    `existing` is for loading history: a person who has left may have been an owner. It is never set by the API.
    """
    row, person, today = _row(conn, org, record), _row(conn, org, owner), organisation(conn, org).today()
    if role not in KINDS[row.kind].owners:
        raise Refused(f"{KINDS[row.kind].label.lower()} has these roles: {', '.join(KINDS[row.kind].owners)}")
    d = t.details["identity"].c
    kind = conn.scalar(sa.select(d.type).where(d.org == org, d.id == owner)) if person.kind == "identity" else None
    if kind not in ACCOUNTABLE:
        raise Refused("only an employee or contractor can be responsible, not an account, an agent or somebody from outside")
    if person.status != "active" and not existing:
        raise Refused(f"{person.name} is not active ({person.status})")
    if record == owner:
        raise Refused("nobody can be made responsible for themselves")
    since, reason = since or today, _reason(reason)
    if since > today:
        raise Refused("ownership cannot start in the future")
    o = t.ownerships.c
    # Locks the current row, so two transfers at the same moment happen one after the other
    now = conn.execute(
        sa.select(t.ownerships).where(o.org == org, o.record == record, o.role == role, o.until.is_(None)).with_for_update()
    ).first()
    if now and now.owner == owner:
        raise Refused(f"{person.name} already has this role")
    if now and since <= now.since:
        raise Refused(f"the present owner took over on {now.since}, so a new one can start on a later day only")
    if now:
        conn.execute(sa.update(t.ownerships).where(o.id == now.id).values(until=since))
    _insert(
        conn,
        sa.insert(t.ownerships).values(
            org=org, record=record, role=role, owner=owner, since=since, reason=reason, approved_by=approved_by
        ),
        "the owner was changed in the meantime",
    )
    _note(
        conn,
        org,
        by,
        "owner changed",
        record,
        reason,
        {"role": role, "owner": now.owner if now else None},
        {"role": role, "owner": owner, "since": since, "approved_by": approved_by},
        owner,
    )
