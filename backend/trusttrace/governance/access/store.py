"""Reads and changes access. Every step leaves a line in the history of the identity, in the same transaction.

Two steps about the same identity never run at the same time: each one first locks the identity's record.
"""

from __future__ import annotations

from dataclasses import fields
from datetime import date, timedelta

import sqlalchemy as sa

from .. import store
from ..model import ACCOUNTABLE, PEOPLE, Refused, Register
from ..store import Conflict, Unknown
from . import tables as t
from .lifecycle import Plan, plan_change
from .model import Access, AccessRequest, Book, Decision, Passed, Permission, Review, ReviewItem, Role
from .model import Conflict as Duties
from .rules import effective, may_manage, may_review, objections, open_steps, steps_needed

# --- reading ---------------------------------------------------------------


def _rows(conn, table: sa.Table, org: str) -> list[sa.Row]:
    return conn.execute(sa.select(table).where(table.c.org == org).order_by(*table.primary_key.columns)).all()


def _as(kind, row: sa.Row, **more):
    return kind(**{f.name: getattr(row, f.name) for f in fields(kind) if f.name in row._fields and f.name not in more}, **more)


def load_book(conn: sa.Connection, org: str) -> Book:
    of_role = _rows(conn, t.role_permissions, org)
    decisions, items = _rows(conn, t.decisions, org), _rows(conn, t.review_items, org)

    def rights(role: str, included: bool) -> frozenset[str]:
        return frozenset(x.permission for x in of_role if x.role == role and x.included == included)

    return Book(
        {p.id: _as(Permission, p) for p in _rows(conn, t.permissions, org)},
        {
            x.id: _as(Role, x, types=tuple(x.types), included=rights(x.id, True), eligible=rights(x.id, False))
            for x in _rows(conn, t.roles, org)
        },
        tuple(_as(Duties, c) for c in _rows(conn, t.conflicts, org)),
        tuple(_as(Access, a) for a in _rows(conn, t.access, org)),
        tuple(_as(Passed, d) for d in _rows(conn, t.passed, org)),
        tuple(
            _as(AccessRequest, q, decisions=tuple(_as(Decision, d) for d in decisions if d.request == q.id))
            for q in _rows(conn, t.requests, org)
        ),
        tuple(
            _as(Review, v, items=tuple(_as(ReviewItem, i) for i in items if i.review == v.id))
            for v in _rows(conn, t.reviews, org)
        ),
    )


def _both(conn, org: str) -> tuple[Register, Book]:
    return store.load(conn, org), load_book(conn, org)


# --- shared checks ---------------------------------------------------------


def _lock(conn, org: str, identity: str) -> None:
    store.lock(conn, org, identity, "identity")


def _actor(r: Register, person: str) -> None:
    x = r.records.get(person)
    if x is None or x.kind != "identity" or x["type"] not in ACCOUNTABLE or x.status != "active":
        raise Refused("only an active employee or contractor can decide or ask")


def _second_line(r: Register, book: Book, person: str) -> None:
    _actor(r, person)
    if r.records[person]["department"] not in book.policy.second_line:
        raise Refused(f"only {' and '.join(book.policy.second_line)} run access reviews")


def _managed(r: Register, book: Book, identity: str, person: str) -> None:
    _actor(r, person)
    if not may_manage(r, book, identity, person):
        raise Refused(
            "this takes the line manager, the owner of the account, or somebody from security or risk, and never oneself"
        )


def _find(rows, id: int, what: str):
    found = next((x for x in rows if x.id == id), None)
    if found is None:
        raise Unknown(f"no {what} {id}")
    return found


def _note(
    conn, org: str, by: str, person: str, action: str, identity: str, reason: str, after: dict, before: dict | None = None
):
    store._note(conn, org, by, action, identity, reason, before or {}, {**after, "person": person})


def _follow_up(conn, org: str, by: str, identity: str, reason: str) -> None:
    """After every change of access: nobody keeps what was passed on by somebody who lost it, and the register says 'can use'
    exactly where access is on record. Guesses stay guesses."""
    for receiver in _stop_passing_on(conn, org, by, identity, reason):
        _follow_up(conn, org, by, receiver, reason)
    r, book = _both(conn, org)
    apps = {book.permissions[p].app for p in effective(r, book).get(identity, {})}
    present = {x.target: x for x in r.links if x.source == identity and x.relation == "uses"}
    for app in sorted(apps - present.keys()):
        store.connect(conn, org, by, identity, "uses", app, reason)
    for app, link in sorted(present.items()):
        if app not in apps and link.basis != "inferred":
            store.disconnect(conn, org, by, link.id, reason)


def _stop_passing_on(conn, org: str, by: str, giver: str, reason: str) -> list[str]:
    """Ends what somebody passed on and no longer holds. Otherwise it would silently work again with their next access."""
    r, book = _both(conn, org)
    can, receivers = effective(r, book).get(giver, {}), set()
    for d in book.passed:
        if d.giver == giver and d.on(r.today) and d.permission not in can:
            conn.execute(sa.update(t.passed).where(t.passed.c.org == org, t.passed.c.id == d.id).values(until=r.today))
            label = book.permissions[d.permission].label
            store._note(conn, org, by, "no longer passed on", giver, reason, {"permission": label}, {}, other=d.receiver)
            receivers.add(d.receiver)
    return sorted(receivers)


def _end(conn, org: str, by: str, person: str, a: Access, book: Book, today: date, reason: str) -> None:
    c = t.access.c
    done = conn.execute(
        sa.update(t.access)
        .where(c.org == org, c.id == a.id, sa.or_(c.until.is_(None), c.until > today))
        .values(until=max(today, a.since))
    )
    if done.rowcount != 1:
        raise Conflict("this access has already ended")
    _note(
        conn, org, by, person, "access ended", a.identity, reason, {"until": today}, {"access": book.label(a), "until": a.until}
    )


def _give(conn, org: str, by: str, person: str, q: AccessRequest, book: Book, today: date, approved_by: str | None) -> None:
    _stop_passing_on(conn, org, by, q.identity, q.reason)  # limited access may have ended since anybody looked
    conn.execute(
        sa.insert(t.access).values(
            org=org,
            identity=q.identity,
            role=q.role,
            permission=q.permission,
            basis=q.basis,
            since=today,
            until=q.until,
            reason=q.reason,
            request=q.id,
            approved_by=approved_by,
        )
    )
    _note(
        conn,
        org,
        by,
        person,
        "access given",
        q.identity,
        q.reason,
        {"access": book.label(q), "basis": q.basis, "until": q.until, "request": q.id},
    )


# --- asking and deciding ---------------------------------------------------


def ask(
    conn: sa.Connection,
    org: str,
    by: str,
    person: str,
    identity: str,
    reason: str,
    *,
    role: str | None = None,
    permission: str | None = None,
    basis: str = "standing",
    until: date | None = None,
) -> int:
    """Somebody asks for access, for themselves or for others. Emergency access starts at once and is judged afterwards."""
    reason = store._reason(reason)
    _lock(conn, org, identity)
    r, book = _both(conn, org)
    _actor(r, person)
    x, policy, today = r.records[identity], book.policy, r.today
    if x.status != "active":
        raise Refused(f"{x.name} is not active ({x.status})")
    if (
        (role is None) == (permission is None)
        or (role and role not in book.roles)
        or (permission and permission not in book.permissions)
    ):
        raise Refused("name one role or one permission that exists")
    if basis == "emergency":
        if role or x["type"] not in PEOPLE or until:
            raise Refused("in an emergency a person gets one permission, and its end is set by the rules")
        until = today + timedelta(days=policy.emergency_days)
    elif basis == "temporary":
        if until is None or not today < until <= today + timedelta(days=policy.longest_temporary):
            raise Refused(f"access for a limited time ends within {policy.longest_temporary} days")
    elif basis != "standing" or until:
        raise Refused("only access for a limited time has an end")
    if wrong := objections(r, book, x, role=book.roles.get(role), permission=permission, basis=basis):
        raise Refused("; ".join(wrong))

    def same(y) -> bool:
        return y.identity == identity and (y.role, y.permission) == (role, permission)

    if any(same(a) for a in book.held(identity, today)):
        raise Refused(f"{x.name} already has this access")
    if any(same(q) and q.status == "open" for q in book.requests):
        raise Conflict("somebody has already asked for this")
    id = conn.execute(
        sa.insert(t.requests).values(
            org=org,
            identity=identity,
            role=role,
            permission=permission,
            basis=basis,
            until=until,
            requested_by=person,
            reason=reason,
            status="open",
            made_on=today,
        )
    ).inserted_primary_key[0]
    q = AccessRequest(id, identity, role, permission, basis, until, person, reason, "open", today)
    _note(
        conn, org, by, person, "access requested", identity, reason, {"access": book.label(q), "basis": basis, "until": until}
    )
    if basis == "emergency":
        _give(conn, org, by, person, q, book, today, None)
        _follow_up(conn, org, by, identity, reason)
    return id


def _open_request(conn, org: str, id: int) -> tuple[Register, Book, AccessRequest]:
    c = t.requests.c
    identity = conn.scalar(sa.select(c.identity).where(c.org == org, c.id == id))
    if identity is None:
        raise Unknown(f"no request {id}")
    _lock(conn, org, identity)
    r, book = _both(conn, org)
    q = _find(book.requests, id, "request")
    if q.status != "open":
        raise Conflict(f"this request is already {q.status}")
    return r, book, q


def _settle(conn, org: str, id: int, status: str) -> None:
    conn.execute(sa.update(t.requests).where(t.requests.c.org == org, t.requests.c.id == id).values(status=status))


def decide(conn: sa.Connection, org: str, by: str, person: str, id: int, approve: bool, reason: str) -> None:
    """One person takes one step. Access starts when every step is approved. One refusal ends the request."""
    reason = store._reason(reason)
    r, book, q = _open_request(conn, org, id)
    _actor(r, person)
    if person in (q.identity, q.requested_by):
        raise Refused("nobody decides on their own access or their own request")
    if any(d.person == person for d in q.decisions):
        raise Refused("one person can take only one of the steps")
    step = next((s for s, able in open_steps(r, book, q).items() if person in able), None)
    if step is None:
        raise Refused(f"{r.records[person].name} is not one of the people who can take the missing step")
    conn.execute(
        sa.insert(t.decisions).values(
            org=org,
            request=id,
            identity=q.identity,
            requested_by=q.requested_by,
            step=step,
            person=person,
            approve=approve,
            reason=reason,
            day=r.today,
        )
    )
    _note(
        conn,
        org,
        by,
        person,
        "request approved" if approve else "request refused",
        q.identity,
        reason,
        {"access": book.label(q), "step": step},
    )
    given = next((a for a in book.access if a.request == id), None)  # only after an emergency
    if not approve:
        _settle(conn, org, id, "rejected")
        if given and given.on(r.today):
            _end(conn, org, by, person, given, book, r.today, reason)
            _follow_up(conn, org, by, q.identity, reason)
        return
    if steps_needed(r, book, q).keys() - {step, *(d.step for d in q.decisions)}:
        return
    if given is None:
        if q.until and q.until <= r.today:
            raise Refused("the time it was asked for is already over. Ask again")
        x = r.records[q.identity]
        if wrong := objections(r, book, x, role=book.roles.get(q.role), permission=q.permission, basis=q.basis):
            raise Refused("; ".join(wrong))  # the person may have moved since the request was made
        owner = next((d.person for d in q.decisions if d.step == "owner"), person)
        _give(conn, org, by, person, q, book, r.today, owner)
        _follow_up(conn, org, by, q.identity, reason)
    _settle(conn, org, id, "approved")


def withdraw(conn: sa.Connection, org: str, by: str, person: str, id: int, reason: str) -> None:
    reason = store._reason(reason)
    r, book, q = _open_request(conn, org, id)
    _actor(r, person)
    if person != q.requested_by:
        raise Refused("only the person who asked can withdraw a request")
    if q.basis == "emergency":
        raise Refused("emergency access was already used, so somebody has to judge it")
    _settle(conn, org, id, "withdrawn")
    _note(conn, org, by, person, "request withdrawn", q.identity, reason, {"access": book.label(q)})


def end_access(conn: sa.Connection, org: str, by: str, person: str, id: int, reason: str) -> str:
    """Ends one access today. Returns the identity."""
    reason = store._reason(reason)
    c = t.access.c
    identity = conn.scalar(sa.select(c.identity).where(c.org == org, c.id == id))
    if identity is None:
        raise Unknown(f"no access {id}")
    _lock(conn, org, identity)
    r, book = _both(conn, org)
    a = _find(book.access, id, "access")
    _actor(r, person)
    if not (may_manage(r, book, identity, person) or may_review(r, book, a, person)):
        raise Refused(
            "this takes the line manager, the owner of the access, or somebody from security or risk, and never oneself"
        )
    _end(conn, org, by, person, a, book, r.today, reason)
    _follow_up(conn, org, by, identity, reason)
    return identity


def take_back(conn: sa.Connection, org: str, by: str, person: str, id: int, reason: str) -> str:
    """Ends today what somebody passed on. Whoever gave it keeps it. Returns the identity that loses it."""
    reason = store._reason(reason)
    c = t.passed.c
    row = conn.execute(sa.select(c.giver, c.receiver).where(c.org == org, c.id == id)).first()
    if row is None:
        raise Unknown(f"nothing passed on has the number {id}")
    _lock(conn, org, row.giver)
    r, book = _both(conn, org)
    _actor(r, person)
    if person != row.giver and not may_manage(r, book, row.receiver, person):
        raise Refused("this takes whoever passed it on, whoever answers for the receiver, or somebody from security or risk")
    d = _find(book.passed, id, "passed-on right")
    if not d.on(r.today):
        raise Conflict("this has already ended")
    conn.execute(sa.update(t.passed).where(c.org == org, c.id == id).values(until=r.today))
    after = {"permission": book.permissions[d.permission].label, "person": person}
    store._note(conn, org, by, "no longer passed on", row.giver, reason, after, {"until": r.today}, other=row.receiver)
    _follow_up(conn, org, by, row.receiver, reason)
    return row.receiver


# --- joining, moving, leaving ----------------------------------------------


def carry_out(
    conn: sa.Connection,
    org: str,
    by: str,
    person: str,
    identity: str,
    seal: str,
    reason: str,
    *,
    department: str | None = None,
    role: str | None = None,
    leaving: bool = False,
) -> Plan:
    """Does exactly what the plan said. If anything has changed since somebody read it, nothing happens."""
    reason = store._reason(reason)
    _lock(conn, org, identity)
    r, book = _both(conn, org)
    _managed(r, book, identity, person)
    plan, x, today = (
        plan_change(r, book, identity, department=department, role=role, leaving=leaving),
        r.records[identity],
        r.today,
    )
    if plan.seal != seal:
        raise Conflict("the records have changed since this plan was made. Read the new plan first")
    for item in plan.items:
        if item.action == "remove":
            _end(conn, org, by, person, _find(book.access, item.access, "access"), book, today, reason)
    for q in book.requests:
        if q.identity == identity and q.status == "open" and q.basis != "emergency" and (leaving or q.role != role):
            _settle(conn, org, q.id, "withdrawn")
            _note(conn, org, by, person, "request withdrawn", identity, reason, {"access": book.label(q)})
    if leaving:
        d = t.passed.c
        conn.execute(
            sa.update(t.passed)
            .where(d.org == org, d.receiver == identity, sa.or_(d.until.is_(None), d.until > today))
            .values(until=today)
        )
        status = "left" if x["type"] in PEOPLE else "retired"
        c = store.t.records.c
        conn.execute(
            sa.update(store.t.records).where(c.org == org, c.id == identity).values(status=status, version=x.version + 1)
        )
        _note(conn, org, by, person, status, identity, reason, {"status": status}, {"status": x.status})
    elif plan.department != x["department"]:
        store.change(conn, org, by, identity, x.version, {"department": plan.department}, reason, moving=True)
    _follow_up(conn, org, by, identity, reason)
    asked = any(q.identity == identity and q.status == "open" and q.role == role for q in book.requests)
    if not asked and any(i.action == "request" for i in plan.items):
        ask(conn, org, by, person, identity, reason, role=role)
    return plan


def join(
    conn: sa.Connection, org: str, by: str, person: str, id: str, name: str, values: dict, manager: str, role: str, reason: str
) -> None:
    """Registers somebody new and asks for the access their job needs. They can do nothing until it is approved."""
    r, book = _both(conn, org)
    _actor(r, person)
    if values.get("type") not in PEOPLE:
        raise Refused("joining is for people. Register accounts and agents in the Enterprise Register")
    if person != manager and r.records[person]["department"] not in book.policy.second_line:
        raise Refused("this takes the future line manager, or somebody from security or risk")
    _actor(r, manager)
    store.create(conn, org, by, "identity", id, name, values, reason)
    store.connect(conn, org, by, id, "reports-to", manager, reason)
    ask(conn, org, by, person, id, reason, role=role)


# --- reviews ---------------------------------------------------------------


def open_review(conn: sa.Connection, org: str, by: str, person: str, name: str, scope: str, due: date) -> int:
    """Lists every access that has to be looked at. Access that is given later belongs to the next review."""
    name = store._name(name)
    r, book = _both(conn, org)
    _second_line(r, book, person)
    if scope not in ("privileged", "all"):
        raise Refused("a review is about privileged access or about all access")
    if due < r.today:
        raise Refused("a review cannot be due in the past")
    found = [a for a in book.access if a.on(r.today) and (scope == "all" or book.privileged(book.gives(a)))]
    if not found:
        raise Refused("there is no access to review")
    id = conn.execute(
        sa.insert(t.reviews).values(org=org, name=name, scope=scope, due=due, opened_on=r.today)
    ).inserted_primary_key[0]
    conn.execute(sa.insert(t.review_items), [{"org": org, "review": id, "access": a.id, "identity": a.identity} for a in found])
    return id


def judge(conn: sa.Connection, org: str, by: str, person: str, item: int, keep: bool, reason: str) -> None:
    """Keep or remove. Whoever removes ends the access at the same moment."""
    reason = store._reason(reason)
    c = t.review_items.c
    row = conn.execute(sa.select(t.review_items).where(c.org == org, c.id == item)).first()
    if row is None:
        raise Unknown(f"no review entry {item}")
    _lock(conn, org, row.identity)
    r, book = _both(conn, org)
    _actor(r, person)
    a = _find(book.access, row.access, "access")
    if not may_review(r, book, a, person):
        raise Refused("this takes the owner of the access or somebody from security or risk, and never oneself")
    if _find(book.reviews, row.review, "review").closed_on:
        raise Conflict("this review is closed")
    done = conn.execute(
        sa.update(t.review_items)
        .where(c.org == org, c.id == item, c.keep.is_(None))
        .values(person=person, keep=keep, reason=reason, day=r.today)
    )
    if done.rowcount != 1:
        raise Conflict("somebody has already decided this")
    _note(
        conn,
        org,
        by,
        person,
        "access confirmed" if keep else "access refused in a review",
        row.identity,
        reason,
        {"access": book.label(a)},
    )
    if not keep and a.on(r.today):
        _end(conn, org, by, person, a, book, r.today, reason)
        _follow_up(conn, org, by, a.identity, reason)


def close_review(conn: sa.Connection, org: str, by: str, person: str, id: int) -> None:
    """Only a complete review can be closed. An access that ended in the meantime needs no decision."""
    r, book = _both(conn, org)
    _second_line(r, book, person)
    review = _find(book.reviews, id, "review")
    access = {a.id: a for a in book.access}
    if left := sum(i.keep is None and access[i.access].on(r.today) for i in review.items):
        raise Refused(
            f"{left} decision{'s are' if left > 1 else ' is'} still missing. A review with gaps says nothing about them"
        )
    c = t.reviews.c
    done = conn.execute(sa.update(t.reviews).where(c.org == org, c.id == id, c.closed_on.is_(None)).values(closed_on=r.today))
    if done.rowcount != 1:
        raise Conflict("this review is already closed")


# --- who a login is --------------------------------------------------------


def visible(conn: sa.Connection, username: str) -> set[str]:
    """Organisations a login may see: its own, and the fictional ones, which live on a fixed day and belong to everybody."""
    o, m = store.t.organisations.c, t.members.c
    return set(
        conn.scalars(
            sa.select(o.id).where(sa.or_(o.frozen_on.is_not(None), o.id.in_(sa.select(m.org).where(m.username == username))))
        )
    )


def acting_person(conn: sa.Connection, org: str, username: str, chosen: str | None) -> str:
    """In a fictional organisation one may play anybody; the history keeps both names. Elsewhere a login is one person."""
    c = t.members.c
    linked = conn.scalar(sa.select(c.person).where(c.org == org, c.username == username))
    if linked is None and store.organisation(conn, org).frozen_on is not None:
        if chosen is None:
            raise Refused("say as whom you act")
        return chosen
    if linked is None:
        raise Refused("your login is not connected to a person of this organisation")
    if chosen not in (None, linked):
        raise Refused("you can act only as yourself")
    return linked


def add_member(conn: sa.Connection, org: str, username: str, person: str | None = None) -> None:
    store.organisation(conn, org)
    store._insert(
        conn,
        sa.insert(t.members).values(org=org, username=username, person=person),
        "this login or person is already connected, or does not exist",
    )
