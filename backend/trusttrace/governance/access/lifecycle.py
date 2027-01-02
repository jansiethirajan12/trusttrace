"""Joining, moving and leaving: compares what somebody has with what the next job needs. A plan changes nothing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from ..model import KINDS, Refused, Register
from .model import Access, Book
from .rules import conflicts, effective, may_manage, objections


@dataclass(frozen=True)
class Item:
    action: str  # remove, keep or request
    what: str
    why: str
    role: str | None
    permission: str | None
    access: int | None  # the present access; empty for something new
    permissions: tuple[str, ...]  # what can be done with it
    privileged: tuple[str, ...]
    applications: tuple[str, ...]
    owners: tuple[str, ...]  # who answers for it
    approval: str  # what is on record about the approval
    confirmation: str  # what is on record about the last review


@dataclass(frozen=True)
class Plan:
    identity: str
    kind: str  # joiner, mover or leaver
    department: str | None
    role: str | None
    items: tuple[Item, ...]
    possible: tuple[str, ...]  # far-reaching rights that the new job may ask for, for a limited time
    conflicts_if_nothing_removed: tuple[str, ...]
    conflicts_afterwards: tuple[str, ...]
    passed_on: tuple[str, ...]  # what others can do only because this identity lets them
    responsibilities: tuple[str, ...]  # records that need a new owner
    reports: tuple[str, ...]  # people who need a new manager
    implications: tuple[str, ...]
    allowed: tuple[str, ...]  # who may carry it out

    @property
    def seal(self) -> str:
        """Changes as soon as the plan does. Whoever confirms it sends this back, so nobody confirms something else."""
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]


def _item(r: Register, book: Book, action: str, why: str, a: Access | None, role: str | None = None) -> Item:
    role, permission = (a.role, a.permission) if a else (role, None)
    brings = sorted(book.roles[role].included if role else {permission})
    apps = sorted({book.permissions[p].app for p in brings})
    owners = {book.roles[role].owner} if role else {r.owner(apps[0], x) for x in ("business", "application")} - {None}
    if a is None:
        approval, confirmation = "Needs an approval before it is given", "New"
    else:
        approval = f"Approved by {r.records[a.approved_by].name}" if a.approved_by else "No approval on record"
        due, last = book.review_due(a), book.confirmed(a)
        confirmation = f"Last confirmed on {last.day}" if last else f"Not confirmed since it was given on {a.since}"
        confirmation += f", overdue since {due}" if due < r.today else f", counts until {due}"
    return Item(
        action,
        book.roles[role].name if role else book.permissions[permission].label,
        why,
        role,
        permission,
        a.id if a else None,
        tuple(book.permissions[p].label for p in brings),
        tuple(book.permissions[p].label for p in sorted(book.privileged(brings))),
        tuple(r.records[x].name for x in apps),
        tuple(sorted(r.records[x].name for x in owners)),
        approval,
        confirmation,
    )


def _judge(r: Register, book: Book, a: Access, department: str | None, role) -> tuple[str, str]:
    """Keep or remove one present access, when somebody changes to this department and role."""
    if a.role:
        held = book.roles[a.role]
        if held.department is None:
            return "keep", "Everybody may hold it, whatever the department."
        if held.department == department:
            return "keep", f"It belongs to {department}."
        return "remove", f"It belongs to {held.department}, and the new job is in {department}."
    label = book.permissions[a.permission].label
    if a.permission in role.included:
        return "keep", f"The role {role.name} needs it too."
    if a.permission in role.eligible and a.until:
        return "keep", f"The role {role.name} may have it for a limited time. It ends by itself on {a.until}."
    return "remove", f"The role {role.name} does not need to {label[0].lower() + label[1:]}."


def _conflict_texts(book: Book, permissions) -> tuple[str, ...]:
    return tuple(
        f"{c.name}: {' and '.join(book.permissions[p].label for p in (a[0], b[0]))}. {c.why}"
        for c, a, b in conflicts(book, permissions)
    )


def plan_change(
    r: Register, book: Book, identity: str, *, department: str | None = None, role: str | None = None, leaving: bool = False
) -> Plan:
    """A joiner has nothing yet, a mover changes department and role, and a leaver loses everything."""
    x = r.records.get(identity)
    if x is None or x.kind != "identity":
        raise Refused(f"no identity called {identity}")
    if x.status != "active" and not leaving:
        raise Refused(f"{x.name} is not active ({x.status})")
    now, today = book.held(identity, r.today), r.today
    target = None
    if not leaving:
        if role not in book.roles:
            raise Refused(f"no role called {role}")
        target = book.roles[role]
        department = department or target.department
        after = type(x)(x.id, x.kind, x.name, x.status, {**x.values, "department": department}, x.version)
        if wrong := objections(r, book, after, role=target, permission=None, basis="standing"):
            raise Refused("; ".join(wrong))
    items = []
    for a in now:
        action, why = ("remove", "Whoever leaves needs no access.") if leaving else _judge(r, book, a, department, target)
        items.append(_item(r, book, action, why, a))
    if target and all(a.role != role for a in now):
        items.append(_item(r, book, "request", f"The new job needs it: {target.purpose}", None, role))
    order = {"remove": 0, "keep": 1, "request": 2}
    items.sort(key=lambda i: (order[i.action], i.what))

    kept = {p for i in items if i.action == "keep" for a in now if a.id == i.access for p in book.gives(a)}
    received = {p for p, held in effective(r, book).get(identity, {}).items() if held.inherited}
    new = target.included if target else frozenset()
    had = {p for a in now for p in book.gives(a)}
    lost = had - kept - new
    passed_on = tuple(
        f"{r.records[d.receiver].name} can {book.permissions[d.permission].label.lower()} only through {x.name}"
        for d in book.passed
        if d.giver == identity and d.on(today) and (leaving or d.permission in lost)
    )
    owned = sorted({(o.record, o.role) for o in r.owners if o.owner == identity and o.on(today)}) if leaving else []
    reports = tuple(sorted(p.name for p in r.linked(identity, "reports-to", back=True))) if leaving else ()
    before, afterwards = _conflict_texts(book, had | new | received), _conflict_texts(book, kept | new | received)

    words = []
    removed = [i for i in items if i.action == "remove"]
    if removed:
        words.append(
            f"{len(removed)} of {len(now)} present access rights end{'s' * (len(removed) == 1)} at once, because nobody "
            "has agreed to them for the new situation."
        )
    if target and any(i.action == "request" for i in items):
        words.append(f"{x.name} cannot use {target.name} until {r.records[target.owner].name} has approved it.")
    if set(before) - set(afterwards):
        words.append("If the old access stayed, one person would hold two duties that have to be apart.")
    if afterwards:
        words.append("Even after the change, two duties remain in one hand. Security has to agree.")
    if passed_on:
        words.append("Others lose what they could do only through this identity.")
    if any("overdue" in i.confirmation for i in items if i.action == "keep"):
        words.append("Some access that stays has not been confirmed for too long. Review it now.")
    if owned:
        words.append(f"{len(owned)} responsibilities are left without an active owner until somebody takes them over.")
    able = tuple(
        sorted(
            p.id
            for p in r.of("identity")
            if p["type"] in ("employee", "contractor") and p.status == "active" and may_manage(r, book, identity, p.id)
        )
    )
    kind = "leaver" if leaving else "mover" if now or x["department"] != department else "joiner"
    return Plan(
        identity,
        kind,
        None if leaving else department,
        role,
        tuple(items),
        tuple(book.permissions[p].label for p in sorted(target.eligible)) if target else (),
        before,
        afterwards,
        passed_on,
        tuple(f"{r.records[rec].name} ({KINDS[r.records[rec].kind].label.lower()}), {who} owner" for rec, who in owned),
        reports,
        tuple(words),
        able,
    )
