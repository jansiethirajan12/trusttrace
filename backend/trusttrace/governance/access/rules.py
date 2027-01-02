"""What an identity can really do, what does not fit together, and who may decide. Pure functions: records in, answers out.

What is really held comes from the same engine that explains authority elsewhere in TrustTrace. So a permission that a person
passes on to an AI agent counts as the agent's, and disappears when the person loses it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from ...domain import Delegation, Grant, Perm, World
from ...engine.authority import Held, effective_authority
from ..model import ACCOUNTABLE, PEOPLE, Record, Register
from ..questions import Question
from .model import Access, AccessRequest, Book, Conflict, Role


def _start(day: date | None) -> datetime | None:
    return datetime.combine(day, time(), UTC) if day else None


def _perm(id: str) -> Perm:
    return Perm(*id.split("#", 1))


Effective = dict[str, dict[str, Held]]  # identity: permission: how it arrived


def effective(r: Register, book: Book, day: date | None = None) -> Effective:
    """Everything each identity can do on a day: through roles, directly, and passed on by others."""
    grants = tuple(
        Grant(f"access:{a.id}", a.identity, _perm(p), _start(a.since), _start(a.until))
        for a in book.access
        for p in sorted(book.gives(a))
    )
    passed = tuple(
        Delegation(
            f"passed:{d.id}", d.giver, d.receiver, "scoped", _start(d.since), frozenset({_perm(d.permission)}), _start(d.until)
        )
        for d in book.passed
    )
    world = World(
        _start(day or r.today),
        {},
        grants,
        passed,
        (),
        (),
        (),
        (),
        (),
        disabled=frozenset(x.id for x in r.of("identity") if x.status != "active"),
    )
    return {who: {str(p): held for p, held in perms.items()} for who, perms in effective_authority(world).items() if perms}


def conflicts(book: Book, permissions) -> list[tuple[Conflict, list[str], list[str]]]:
    """Forbidden pairs of duties among these permissions, with the permissions that bring each half."""
    out = []
    for c in book.conflicts:
        halves = [sorted(p for p in permissions if book.permissions[p].duty == duty) for duty in (c.first, c.second)]
        if all(halves):
            out.append((c, *halves))
    return out


# --- may it be given, and who decides? --------------------------------------


def objections(
    r: Register, book: Book, identity: Record, *, role: Role | None, permission: str | None, basis: str
) -> list[str]:
    """Attributes that rule it out: type and department of the identity, kind of permission, sensitivity of the data."""
    out, type_ = [], identity["type"]
    if role and type_ not in role.types:
        out.append(f"the role {role.name} is not for the type {type_.replace('-', ' ')}")
    if role and role.department and role.department != identity["department"]:
        out.append(f"the role {role.name} is only for the department {role.department}")
    wanted = role.included if role else {permission}
    privileged = book.privileged(wanted)
    if privileged and type_ == "third-party":
        out.append("far-reaching rights are not given to people from outside")
    if privileged and type_ in PEOPLE and basis == "standing":
        out.append("people get far-reaching rights for a limited time only")
    restricted = any(r.records[book.permissions[p].app]["data_class"] == "restricted" for p in wanted)
    if restricted and type_ == "third-party" and basis == "standing":
        out.append("people from outside see restricted data for a limited time only")
    return out


def steps_needed(r: Register, book: Book, request: AccessRequest) -> dict[str, str]:
    """Which approvals a request needs, each with the reason. Worked out again at every decision, because access may have
    changed since somebody asked."""
    steps = {"owner": "The owner answers for who can use it."}
    new = book.gives(request)
    has = effective(r, book).get(request.identity, {}).keys()
    if book.privileged(new):
        steps["security"] = "It is far-reaching."
    now = {c.id for c, *_ in conflicts(book, has)}
    found = [c for c, *_ in conflicts(book, has | new) if request.basis == "emergency" or c.id not in now]
    if found:
        steps["security"] = f"Together with what is already held, it breaks the rule: {', '.join(c.name for c in found)}."
    return steps


def deciders(r: Register, book: Book, request: AccessRequest, step: str) -> list[str]:
    """Who may take this step. Never the person who asked, the one who benefits, or somebody who already decided."""
    if step == "security":
        able = {x.id for x in r.of("identity") if x["department"] in book.policy.second_line and x["type"] in ACCOUNTABLE}
    elif request.role:
        able = {book.roles[request.role].owner}
    else:
        app = book.permissions[request.permission].app
        able = {r.owner(app, role) for role in ("business", "application")}
    able -= {None, request.identity, request.requested_by, *(d.person for d in request.decisions)}
    return sorted(x for x in able if r.records[x].status == "active")


def open_steps(r: Register, book: Book, request: AccessRequest) -> dict[str, list[str]]:
    """What is still to be decided, and by whom it can be."""
    done = {d.step for d in request.decisions}
    return {s: deciders(r, book, request, s) for s in steps_needed(r, book, request) if s not in done}


def may_manage(r: Register, book: Book, identity: str, person: str) -> bool:
    """Who may move somebody or end their access: the line manager, the owner of an account, security or risk. Never oneself."""
    if person == identity:
        return False
    answerable = {m.id for m in r.linked(identity, "reports-to")} | {r.owner(identity, "accountable")}
    return person in answerable or r.records[person]["department"] in book.policy.second_line


def may_review(r: Register, book: Book, a: Access, person: str) -> bool:
    if person == a.identity:
        return False
    owners = (
        {book.roles[a.role].owner}
        if a.role
        else {r.owner(book.permissions[a.permission].app, role) for role in ("business", "application")}
    )
    return person in owners or r.records[person]["department"] in book.policy.second_line


# --- what does not fit ------------------------------------------------------


@dataclass(frozen=True)
class State:
    r: Register
    book: Book
    can: Effective

    def name(self, id: str | None) -> str:
        return self.r.records[id].name if id else "nobody"

    def active(self) -> Iterator[tuple[Record, Access]]:
        for a in self.book.access:
            if a.on(self.r.today):
                yield self.r.records[a.identity], a

    def route(self, permission: str, held: Held) -> str:
        """'Release a payment: Katya Moreno, who passed it on to Customer Assist agent'"""
        text = f"{self.book.permissions[permission].label}: {self.name(held.chain[0])}"
        return text + "".join(f", who passed it on to {self.name(x)}" for x in held.chain[1:])


Rule = Callable[[State], Iterator[Question]]
RULES: dict[str, Rule] = {}


def rule(function: Rule) -> Rule:
    RULES[function.__name__.replace("_", "-")] = function
    return function


@rule
def duties_in_one_hand(s):
    for who, perms in s.can.items():
        for c, first, second in conflicts(s.book, perms):
            routes = " ".join(f"{s.route(p, perms[p])}." for p in (*first, *second))
            givers = sorted({x for p in (*first, *second) for x in perms[p].chain[:-1]})
            yield Question(
                "duties-in-one-hand",
                "contradiction",
                who,
                f"{c.name}. {routes}",
                c.why,
                "Remove one half, or have security agree to a control that makes up for it.",
                (*givers, *sorted({s.book.permissions[p].app for p in (*first, *second)})),
            )


@rule
def access_after_leaving(s):
    for x, a in s.active():
        if x.status in ("left", "retired"):
            yield Question(
                "access-after-leaving",
                "contradiction",
                x.id,
                f"The status is '{x.status}', but {s.book.label(a)} was never ended.",
                "Nobody watches an account whose owner is gone.",
                "End the access today.",
            )


@rule
def access_not_approved(s):
    for x, a in s.active():
        if a.approved_by is None and a.basis != "emergency":
            yield Question(
                "access-not-approved",
                "missing",
                x.id,
                f"Nobody is on record who approved {s.book.label(a)}.",
                "It may have been agreed and never written down. The records cannot tell.",
                "Find the approval, or ask for the access again.",
            )


@rule
def role_of_another_job(s):
    for x, a in s.active():
        role = s.book.roles.get(a.role)
        if role and role.department and role.department != x["department"] and x.status == "active":
            yield Question(
                "role-of-another-job",
                "contradiction",
                x.id,
                f"{x.name} works in {x['department'] or 'no department'}, but holds the role {role.name} of {role.department}.",
                "Access that stays after a move adds up over the years.",
                "End it, or explain the exception.",
            )


@rule
def standing_privilege(s):
    for x, a in s.active():
        if x["type"] in PEOPLE and a.until is None and (found := s.book.privileged(s.book.gives(a))):
            yield Question(
                "standing-privilege",
                "contradiction",
                x.id,
                f"{', '.join(s.book.permissions[p].label for p in sorted(found))} has no end date.",
                "People should hold far-reaching rights only while they need them.",
                "Replace it with access for a limited time.",
            )


@rule
def not_used(s):
    limit = s.r.today - timedelta(days=s.book.policy.dormant_days)
    for x, a in s.active():
        last = a.last_used or a.since
        if last < limit and x.status == "active":
            used = f"was last used on {a.last_used}" if a.last_used else f"was never used since {a.since}"
            yield Question(
                "not-used",
                "overdue",
                x.id,
                f"{s.book.label(a)} {used}.",
                "Access that nobody uses helps only an attacker. The job may need it rarely, so ask first.",
                "Confirm the need, or end it.",
            )


@rule
def confirmation_overdue(s):
    for x, a in s.active():
        due = s.book.review_due(a)
        if due < s.r.today and x.status == "active" and a.basis == "standing":
            last = s.book.confirmed(a)
            text = f"last confirmed on {last.day}" if last else f"never confirmed since {a.since}"
            yield Question(
                "confirmation-overdue",
                "overdue",
                x.id,
                f"{s.book.label(a)} was {text}. That counted until {due}.",
                "Needs change, and nobody has looked again.",
                "Include it in an access review.",
            )


@rule
def emergency_not_reviewed(s):
    for q in s.book.requests:
        due = q.made_on + timedelta(days=s.book.policy.emergency_review_days)
        if q.basis == "emergency" and q.status == "open" and due < s.r.today:
            yield Question(
                "emergency-not-reviewed",
                "overdue",
                q.identity,
                f"{s.book.label(q)} was used in an emergency on {q.made_on}, and nobody has checked it since.",
                "Emergency access skips the approval. Without a check afterwards, it is a way around every rule.",
                "Somebody else decides whether it was justified.",
            )


@rule
def review_not_finished(s):
    for v in s.book.reviews:
        left = [i for i in v.items if i.keep is None]
        if v.closed_on is None and v.due < s.r.today and left:
            for who in sorted({i.identity for i in left}):
                mine = sum(i.identity == who for i in left)
                yield Question(
                    "review-not-finished",
                    "overdue",
                    who,
                    f"{v.name} was due on {v.due}. {mine} of its decisions about {s.name(who)} "
                    f"{'is' if mine == 1 else 'are'} missing.",
                    "A review that leaves out accounts says nothing about them.",
                    "Decide: keep or remove.",
                )


@rule
def use_without_access(s):
    """The register says 'can use', and the access records say nothing about it."""
    for link in s.r.links:
        if link.relation != "uses" or link.basis == "inferred" or s.r.records[link.source].status != "active":
            continue
        given = any(s.book.permissions[p].app == link.target for p in s.can.get(link.source, {}))
        if not given:
            yield Question(
                "use-without-access",
                "contradiction",
                link.source,
                f"It is on record that it can use {s.name(link.target)}, but not with which access.",
                "Nobody can review what is not written down.",
                "Record the access, or end the connection.",
                (link.target,),
            )


def access_questions(r: Register, book: Book) -> list[Question]:
    state = State(r, book, effective(r, book))
    found = [q for check in RULES.values() for q in check(state)]
    order = ("contradiction", "overdue", "missing")
    return sorted(found, key=lambda q: (order.index(q.nature), q.record, q.rule, q.what))
