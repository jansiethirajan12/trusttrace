"""The steps of a risk: identify, rate, confirm, treat, accept, work, rate again, close. Each leaves a line in its history.

Two steps about the same risk never run at the same time: each one first locks the risk's record.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta

import sqlalchemy as sa

from .. import store
from ..controls.rules import summary
from ..model import ACCOUNTABLE, Record, Refused, Register
from ..store import Conflict, Unknown
from . import tables as t
from .method import Judged, Method, Rating, checked, rate
from .model import TREATMENTS, Action, Assessment, RiskBook, Treatment
from .rules import closers, closing_obstacles, confirmers, finishers, may_conclude, today, treatment_deciders, working_controls


def _rows(conn, table: sa.Table, org: str) -> list[sa.Row]:
    return conn.execute(sa.select(table).where(table.c.org == org).order_by(*table.primary_key.columns)).all()


def _as(kind, row: sa.Row, **more):
    return kind(**{f.name: getattr(row, f.name) for f in fields(kind) if f.name in row._fields and f.name not in more}, **more)


def load_risks(conn: sa.Connection, org: str) -> RiskBook:
    methods, actions = _rows(conn, t.methods, org), _rows(conn, t.actions, org)
    return RiskBook(
        {m.version: Method(m.version, m.body) for m in methods},
        {m.version: {"made_by": m.made_by, "made_on": m.made_on, "reason": m.reason} for m in methods},
        tuple(
            _as(Assessment, a, controls=tuple(Judged(**c) for c in a.controls), why=tuple(a.why))
            for a in _rows(conn, t.assessments, org)
        ),
        tuple(
            _as(Treatment, x, actions=tuple(_as(Action, y) for y in actions if y.treatment == x.id))
            for x in _rows(conn, t.treatments, org)
        ),
    )


# --- shared checks ----------------------------------------------------------


def _open(conn, org: str, risk: str, person: str) -> tuple[Register, RiskBook, Record]:
    """Locks the risk, reads everything, and checks that this person can act at all."""
    store.lock(conn, org, risk, "risk")
    r, book = store.load(conn, org), load_risks(conn, org)
    _actor(r, person)
    if book.method is None:
        raise Refused("there is no method yet. An administrator has to write one first")
    return r, book, r.records[risk]


def _actor(r: Register, person: str) -> None:
    x = r.records.get(person)
    if x is None or x.kind != "identity" or x["type"] not in ACCOUNTABLE or x.status != "active":
        raise Refused("only an active employee or contractor can do this")


def _allowed(r: Register, able: list[str], person: str, what: str) -> None:
    if person not in able:
        names = ", ".join(r.records[p].name for p in able) or "nobody at the moment"
        raise Refused(f"{r.records[person].name} may not {what}. Possible: {names}")


def _find(conn, table: sa.Table, org: str, id: int, what: str) -> sa.Row:
    row = conn.execute(sa.select(table).where(table.c.org == org, table.c.id == id)).first()
    if row is None:
        raise Unknown(f"no {what} {id}")
    return row


def _note(conn, org, by, person, action, risk, reason, after: dict, before: dict | None = None) -> None:
    store._note(conn, org, by, action, risk, reason, before or {}, {**after, "person": person})


def _status(conn, org: str, x: Record, status: str, accepted_until: date | None = None) -> None:
    c, d = store.t.records.c, store.t.details["risk"].c
    conn.execute(sa.update(store.t.records).where(c.org == org, c.id == x.id).values(status=status, version=x.version + 1))
    conn.execute(sa.update(store.t.details["risk"]).where(d.org == org, d.id == x.id).values(accepted_until=accepted_until))


def _apply(conn, org: str, x: Record, now: Treatment | None) -> None:
    """The status of an open, rated risk follows from the treatment that applies."""
    accepted = now and now.kind == "accept"
    _status(conn, org, x, "accepted" if accepted else "in-treatment" if now else "assessed", now.until if accepted else None)


def _end_treatment(conn, org: str, id: int, day: date, because: str) -> None:
    conn.execute(
        sa.update(t.treatments)
        .where(t.treatments.c.org == org, t.treatments.c.id == id)
        .values(ended_on=day, ended_because=because)
    )


# --- the method --------------------------------------------------------------


def set_method(conn: sa.Connection, org: str, by: str, based_on: int, body: dict, reason: str) -> int:
    """Adds a version. Old ratings keep the version they were made with. Only administrators get here."""
    today_, reason = store.organisation(conn, org).today(), store._reason(reason)
    r, book = store.load(conn, org), load_risks(conn, org)
    clean = checked(body, {x["department"] for x in r.of("identity") if x["department"]})
    latest = book.method.version if book.method else 0
    if based_on != latest:
        raise Conflict("somebody wrote a newer version in the meantime. Read it first")
    if book.method and book.method.body == clean:
        raise Refused("nothing would change")
    store._insert(
        conn,
        sa.insert(t.methods).values(org=org, version=latest + 1, body=clean, made_by=by, reason=reason, made_on=today_),
        "somebody wrote a newer version in the meantime. Read it first",
    )
    return latest + 1


# --- identify and rate ------------------------------------------------------


def identify(
    conn: sa.Connection,
    org: str,
    by: str,
    person: str,
    id: str,
    name: str,
    values: dict,
    affects: list[str],
    owner: str,
    reason: str,
) -> None:
    """Registers a risk together with what it would affect and who answers for it."""
    _actor(store.load(conn, org), person)
    if not affects:
        raise Refused("say what it would affect")
    store.create(conn, org, by, "risk", id, name, values, reason)
    for target in dict.fromkeys(affects):
        store.connect(conn, org, by, id, "affects", target, reason)
    store.give_ownership(conn, org, by, id, "risk", owner, reason)


@dataclass(frozen=True)
class Judgement:
    """What a person says. The rating is not among it, because it is calculated."""

    scenario: str
    likelihood: int
    likelihood_reason: str
    impacts: dict[str, int]
    impact_reason: str
    controls: dict[str, tuple[str, str]]  # control: conclusion, reason


def work_out(r: Register, method: Method, risk: str, j: Judgement) -> tuple[list[Judged], Rating]:
    """Checks the judgements and calculates. Stores nothing, so it also serves as a preview."""
    if not 1 <= j.likelihood <= len(method["likelihood"]):
        raise Refused(f"likelihood goes from 1 to {len(method['likelihood'])}")
    if set(j.impacts) != set(method["areas"]) or not all(1 <= x <= len(method["impact"]) for x in j.impacts.values()):
        raise Refused(f"judge the impact from 1 to {len(method['impact'])} for: {', '.join(method['areas'])}")
    controls = {c.id: c for c in working_controls(r, risk)}
    if set(j.controls) != set(controls):
        raise Refused(
            f"say something about each control in operation: {', '.join(c.name for c in controls.values()) or 'there is none'}"
        )
    judged = []
    for c in controls.values():
        conclusion, why = j.controls[c.id]
        if conclusion not in may_conclude(r, c):
            raise Refused(f"'{c.name}' cannot be called '{conclusion.replace('-', ' ')}'. {summary(r, c)}")
        if conclusion != "not-shown":
            why = store._reason(why)
        judged.append(Judged(c.id, c.name, c["nature"], conclusion, why.strip()))
    return judged, rate(method, j.likelihood, j.impacts, judged)


def assess(conn: sa.Connection, org: str, by: str, person: str, risk: str, j: Judgement) -> int:
    """Stores the judgements and the rating that follows. It counts as soon as somebody else has confirmed it.

    That also holds for a closed risk: a confirmed new rating opens it again."""
    r, book, x = _open(conn, org, risk, person)
    scenario, why_likely, why_impact = (store._reason(s) for s in (j.scenario, j.likelihood_reason, j.impact_reason))
    if book.waiting(risk):
        raise Conflict("an assessment already waits to be confirmed")
    judged, rating = work_out(r, book.method, risk, j)
    id = store._insert(
        conn,
        sa.insert(t.assessments).values(
            org=org,
            risk=risk,
            method=book.method.version,
            category=x["category"],
            scenario=scenario,
            likelihood=j.likelihood,
            likelihood_reason=why_likely,
            impacts=j.impacts,
            impact_reason=why_impact,
            controls=[asdict(c) for c in judged],
            inherent=rating.inherent,
            residual=rating.residual,
            likelihood_after=rating.likelihood,
            impact_after=rating.impact,
            why=list(rating.why),
            person=person,
            day=r.today,
        ),
        "an assessment already waits to be confirmed",
    ).inserted_primary_key[0]
    _note(
        conn,
        org,
        by,
        person,
        "risk assessed",
        risk,
        scenario,
        {"inherent": rating.inherent, "residual": rating.residual, "method": book.method.version},
    )
    return id


def confirm(conn: sa.Connection, org: str, by: str, person: str, id: int, agree: bool, reason: str) -> str:
    """A second person agrees with the judgements or not. Returns the risk."""
    reason = store._reason(reason)
    risk = _find(conn, t.assessments, org, id, "assessment").risk
    r, book, x = _open(conn, org, risk, person)
    a = next(a for a in book.assessments if a.id == id)
    if a.confirmed is not None:
        raise Conflict("this assessment is already decided")
    _allowed(r, confirmers(r, book.method, a), person, "decide on this assessment")
    if agree and (why := today(r, book, a).outdated):
        raise Refused(f"it is out of date: {'; '.join(why)}. Reject it and assess again")
    before = book.current(risk)
    conn.execute(
        sa.update(t.assessments)
        .where(t.assessments.c.org == org, t.assessments.c.id == id)
        .values(decided_by=person, confirmed=agree, decision_reason=reason, decided_on=r.today)
    )
    _note(
        conn,
        org,
        by,
        person,
        "rating confirmed" if agree else "rating rejected",
        risk,
        reason,
        {"residual": a.residual},
        {"residual": before.residual} if before else None,
    )
    if not agree:
        return risk
    because = f"The risk was rated again, as {a.residual}"
    if (p := book.proposal(risk)) and p.kind == "accept":  # it was asked for another rating
        _end_treatment(conn, org, p.id, r.today, because)
    now = book.treatment(risk)
    if now and now.kind == "accept" and (book.method.worse(a.residual, now.rating) or not now.accepts(r.today)):
        _end_treatment(conn, org, now.id, r.today, because)
        now = None
    _apply(conn, org, x, now)
    return risk


# --- treat ------------------------------------------------------------------


def propose(
    conn: sa.Connection,
    org: str,
    by: str,
    person: str,
    risk: str,
    kind: str,
    plan: str,
    *,
    until: date | None = None,
    actions: list[tuple[str, str, date]] = (),
) -> int:
    """`actions` are (what, owner, due). An acceptance has a last day instead."""
    plan = store._reason(plan)
    r, book, x = _open(conn, org, risk, person)
    a, method = book.current(risk), book.method
    if kind not in TREATMENTS:
        raise Refused(f"a treatment is one of: {', '.join(TREATMENTS)}")
    if a is None or x.status == "closed":
        raise Refused("only an open risk with a confirmed rating can be treated")
    if book.proposal(risk):
        raise Conflict("another proposal waits for a decision")
    if kind == "accept":
        rule = method["accept"].get(a.residual, {"by": [], "days": 0})
        if why := today(r, book, a).outdated:
            raise Refused(f"assess it again first: {'; '.join(why)}")
        if not method.worse(a.residual, method.appetite(x["category"])):
            raise Refused("it is within the limit, so there is nothing to accept")
        if not rule["by"]:
            raise Refused(f"nobody may accept a risk rated {a.residual}")
        if until is None or not r.today < until <= r.today + timedelta(days=rule["days"]):
            raise Refused(f"a risk rated {a.residual} can be accepted for {rule['days']} days at most")
        if actions:
            raise Refused("accepting is not a plan to reduce it. Choose one")
    elif until or not actions:
        raise Refused("say what will be done, by whom and until when")
    for what, owner, due in actions:
        store._reason(what)
        if owner not in r.records:
            raise Refused(f"no person called {owner}")
        _actor(r, owner)
        if due < r.today:
            raise Refused("an action cannot be due in the past")
    id = store._insert(
        conn,
        sa.insert(t.treatments).values(
            org=org,
            risk=risk,
            assessment=a.id,
            rating=a.residual,
            kind=kind,
            plan=plan,
            until=until,
            proposed_by=person,
            proposed_on=r.today,
        ),
        "another proposal waits for a decision",
    ).inserted_primary_key[0]
    for what, owner, due in actions:
        conn.execute(sa.insert(t.actions).values(org=org, treatment=id, what=what.strip(), owner=owner, due=due))
    _note(conn, org, by, person, "treatment proposed", risk, plan, {"kind": kind, "until": until, "rating": a.residual})
    return id


def decide(conn: sa.Connection, org: str, by: str, person: str, id: int, agree: bool, reason: str) -> str:
    """Agrees to a treatment or not. Accepting takes somebody who is entitled for this rating. Returns the risk."""
    reason = store._reason(reason)
    risk = _find(conn, t.treatments, org, id, "treatment").risk
    r, book, x = _open(conn, org, risk, person)
    p = next(p for p in book.treatments if p.id == id)
    if p.agreed is not None or p.ended_on:
        raise Conflict("this proposal is already decided")
    _allowed(r, treatment_deciders(r, book.method, p), person, f"decide to {p.kind} a risk rated {p.rating}")
    if agree and p.kind == "accept":
        why = list(today(r, book, book.current(risk)).outdated)
        days = book.method["accept"].get(p.rating, {"days": 0})["days"]
        if not r.today <= p.until <= p.proposed_on + timedelta(days=days):
            why.append("its dates no longer fit")
        if why:
            raise Refused(f"the proposal is out of date: {'; '.join(why)}. Refuse it and propose again")
    values = {"decided_by": person, "agreed": agree, "decision_reason": reason, "decided_on": r.today}
    if not agree:
        values |= {"ended_on": r.today, "ended_because": "It was refused"}
    if agree and (old := book.treatment(risk)):  # until this moment, what was agreed before applied
        _end_treatment(conn, org, old.id, r.today, "Replaced by a newer decision")
    conn.execute(sa.update(t.treatments).where(t.treatments.c.org == org, t.treatments.c.id == id).values(**values))
    _note(conn, org, by, person, "treatment agreed" if agree else "treatment refused", risk, reason, {"kind": p.kind})
    if agree:
        _apply(conn, org, x, p)
    return risk


def finish(conn: sa.Connection, org: str, by: str, person: str, id: int, note: str, evidence: str | None = None) -> str:
    """Says that an action is done. The rating stays as it is until somebody assesses the risk again. Returns the risk."""
    note = store._reason(note)
    treatment = _find(conn, t.treatments, org, _find(conn, t.actions, org, id, "action").treatment, "treatment")
    r, book, x = _open(conn, org, treatment.risk, person)
    now = book.treatment(x.id)
    action = next((a for a in now.actions if a.id == id), None) if now else None
    if action is None:
        raise Refused("this action does not belong to an agreed treatment that still applies")
    if action.done_on:
        raise Conflict("this action is already done")
    _allowed(r, finishers(r, book.method, x.id, action), person, "say that this is done")
    if evidence and (evidence not in r.records or r.records[evidence].kind != "evidence"):
        raise Refused(f"no evidence called {evidence}")
    conn.execute(
        sa.update(t.actions)
        .where(t.actions.c.org == org, t.actions.c.id == id)
        .values(
            done_on=r.today,
            done_by=person,
            note=note,
            rated_then=max((a.id for a in book.assessments if a.risk == x.id), default=None),
            evidence=evidence,
        )
    )
    _note(conn, org, by, person, "action done", x.id, note, {"action": action.what, "evidence": evidence})
    return x.id


def close(conn: sa.Connection, org: str, by: str, person: str, risk: str, reason: str) -> None:
    """Somebody independent confirms that the risk is small enough. An accepted or merely worked-on risk cannot be closed."""
    reason = store._reason(reason)
    r, book, x = _open(conn, org, risk, person)
    if why := closing_obstacles(r, book, risk):
        raise Refused(f"it cannot be closed: {'; '.join(why)}")
    _allowed(r, closers(r, book, risk), person, "close this risk")
    if now := book.treatment(risk):
        _end_treatment(conn, org, now.id, r.today, "The risk was closed")
    _status(conn, org, x, "closed")
    _note(conn, org, by, person, "risk closed", risk, reason, {"status": "closed"}, {"status": x.status})
