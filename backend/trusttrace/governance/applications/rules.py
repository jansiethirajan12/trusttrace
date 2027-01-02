"""Whether an application may take its next step, who has to agree to what, and what does not fit. Pure functions."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta

from ..access.model import Book
from ..access.rules import effective
from ..controls.rules import SECOND_LINE, possible
from ..controls.rules import latest as latest_test
from ..model import ACCOUNTABLE, KINDS, PEOPLE, Record, Register
from ..questions import Question
from ..risk.model import RiskBook
from .impact import FACT, LINKED, Change, sentence, sentence_of
from .model import (
    AREAS,
    ASSESSMENT_DAYS,
    ENDS_SOON,
    FACTS,
    LINE,
    MOVES,
    PRIVILEGED_LIMIT,
    AppAssessment,
    AppBook,
    GovRequest,
)


@dataclass(frozen=True)
class State:
    """Everything the rules look at."""

    r: Register
    book: AppBook
    access: Book
    risks: RiskBook


def _names(r: Register, ids) -> str:
    return ", ".join(sorted(r.records[i].name for i in ids))


def _gone(x: Record) -> bool:
    return x.status in ("retired", "closed", "ended", "left", "rejected")


SPOKEN = {
    "criticality": "how important it is",
    "data_class": "its most sensitive data",
    "hosting": "where it runs",
    "technology": "what it is built with",
    "needs": "the applications it needs",
    "providers": "its suppliers",
}


# --- assessments ------------------------------------------------------------


def facts_of(r: Register, app: str) -> dict:
    """What an assessment rests on, as it is today."""
    x = r.records[app]
    return {
        **{k: x[k] for k in ("criticality", "data_class", "hosting", "technology")},
        "needs": sorted(y.id for y in r.linked(app, "needs")),
        "providers": sorted(y.id for y in r.linked(app, "provides", back=True)),
    }


def changed_facts(r: Register, a: AppAssessment) -> list[str]:
    now = facts_of(r, a.app)
    return [k for k in FACTS if a.facts.get(k) != now[k]]


def outdated(r: Register, a: AppAssessment) -> list[str]:
    """Why somebody has to look again. Empty: it still counts."""
    out = [f"{SPOKEN[k]} changed since" for k in changed_facts(r, a)]
    if (due := a.day + timedelta(days=ASSESSMENT_DAYS)) < r.today:
        out.append(f"it was due again on {due}")
    return out


def areas_to_repeat(r: Register, a: AppAssessment) -> list[str]:
    stale = {area for k in changed_facts(r, a) for area in FACTS[k]}
    if a.day + timedelta(days=ASSESSMENT_DAYS) < r.today:
        stale = set(AREAS)
    return [k for k in AREAS if k in stale]


def _said(a: AppAssessment, answer: str) -> list[str]:
    return [k for k in AREAS if a.answers[k]["answer"] == answer]


# --- people -----------------------------------------------------------------


def _active(r: Register) -> set[str]:
    return {x.id for x in r.of("identity") if x["type"] in ACCOUNTABLE and x.status == "active"}


def second_line(r: Register) -> set[str]:
    return {i for i in _active(r) if r.records[i]["department"] in SECOND_LINE}


def owners(r: Register, app: str) -> set[str]:
    return {o for role in KINDS[r.records[app].kind].owners if (o := r.owner(app, role))} & _active(r)


def assessors(r: Register, app: str) -> list[str]:
    """Those who know it, and those who look at it from outside."""
    return sorted(owners(r, app) | second_line(r))


def confirmers(r: Register, a: AppAssessment) -> list[str]:
    """Security or risk, but neither who wrote it nor an owner of the application."""
    return sorted(second_line(r) - owners(r, a.app) - {a.person})


def askers(r: Register, app: str) -> list[str]:
    """Who may plan a change or a step: its owners, the managers of projects that change it, security and risk."""
    managers = {r.owner(p.id, "manager") for p in r.linked(app, "changes", back=True) if not _gone(p)}
    return sorted((owners(r, app) | second_line(r) | managers) & _active(r))


@dataclass(frozen=True)
class Need:
    """One voice that is needed. `given` by the person who asked, or by an agreement."""

    key: str
    why: str
    able: tuple[str, ...]
    given: str | None = None


def needs(r: Register, q: GovRequest) -> list[Need]:
    """Which voices a request needs, worked out again each time. Somebody other than the person who asked is always among them.

    One agreement counts for everything this person may speak for. Security and risk never include an owner.
    """
    wanted = _transfer(r, q) if q.kind == "transfer" else _application(r, q)
    agreed = {a.person for a in q.agreements if a.agree}
    out = []
    for key, why, able in wanted:
        given = q.person if q.person in able and key != "second" else next((p for p in sorted(agreed) if p in able), None)
        out.append(Need(key, why, tuple(sorted(able - {q.person} - agreed)) if given is None else (), given))
    return out


def _application(r: Register, q: GovRequest) -> list[tuple[str, str, set[str]]]:
    def owner(id: str, role: str) -> set[str]:
        return {r.owner(id, role)} & _active(r)

    out = [("business", "The business owner answers for what it is used for", owner(q.record, "business"))]
    fact = FACT.get(q.topic, q.topic)
    if q.kind == "move" or fact in ("hosting", "technology", "needs") or q.topic == "switch-off":
        out.append(("technical", "The technical owner has to run it", owner(q.record, "technical")))
    if q.topic in LINKED and LINKED[q.topic][1] == "third-party":
        name = r.records[q.value].name
        out.append(("supplier", f"Somebody answers for the contract with {name}", owner(q.value, "relationship")))
    if q.topic in LINKED and LINKED[q.topic][1] == "application":
        name = r.records[q.value].name
        out.append(("other", f"{name} would be relied on differently", owner(q.value, "application")))
    if q.topic in ("retiring", "retired"):
        for s in r.linked(q.record, "supports"):
            out.append((f"service:{s.id}", f"'{s.name}' relies on it", owner(s.id, "business")))
    able = second_line(r) - owners(r, q.record) - {q.person}
    return [*out, ("second", "Security or risk looks at it from outside", able)]


def _transfer(r: Register, q: GovRequest) -> list[tuple[str, str, set[str]]]:
    """The new one agrees, and somebody who neither asked nor gains by it."""
    if q.topic == LINE:
        new = ("new", f"{r.records[q.value].name} would become line manager", {q.value} & _active(r))
        present = {m.id for m in r.linked(q.record, "reports-to")}
        able = ((present & _active(r)) | second_line(r)) - {q.record, q.person, q.value}
        return [new, ("second", "The present line manager, security or risk", able)]
    new = ("new", f"{r.records[q.value].name} would answer for it", {q.value} & _active(r))
    now = r.owner(q.record, q.topic)
    above = {m.id for m in r.linked(now, "reports-to")} if now else set()
    able = (({now} | above) & _active(r) | second_line(r)) - {q.person, q.value}
    return [new, ("second", "The present owner, their line manager, security or risk", able)]


def voices(r: Register, q: GovRequest) -> list[str]:
    """Who can say something about it now."""
    return sorted({p for n in needs(r, q) for p in n.able})


def complete(r: Register, q: GovRequest) -> bool:
    return all(n.given for n in needs(r, q))


def withdrawers(r: Register, q: GovRequest) -> list[str]:
    return [q.person]


# --- the lifecycle ----------------------------------------------------------


def still_used(r: Register, app: str) -> list[str]:
    """Whoever would be left without it."""
    out = [f"'{x.name}' still relies on it" for x in r.linked(app, "supports") if not _gone(x)]
    out += [f"'{x.name}' still needs it" for x in r.linked(app, "needs", back=True) if not _gone(x)]
    users = [x for x in r.linked(app, "uses", back=True) if not _gone(x)]
    return out + ([f"still in use by {', '.join(x.name for x in users)}"] if users else [])


def _owners_gate(s: State, x: Record) -> Iterator[str]:
    for role in KINDS["application"].owners:
        owner = s.r.owner(x.id, role)
        if owner is None or s.r.records[owner].status != "active":
            yield f"it has no active {role} owner"


def _assessed_gate(s: State, x: Record) -> Iterator[str]:
    a = s.book.current(x.id)
    if a is None:
        yield "it has no confirmed assessment"
        return
    yield from (f"its assessment is out of date: {why}" for why in outdated(s.r, a))
    yield from (f"nobody knows yet: {AREAS[k]}" for k in _said(a, "unknown"))


def _concerns_gate(s: State, x: Record) -> Iterator[str]:
    """Something that is known to be wrong has to be somebody's task."""
    a, r = s.book.current(x.id), s.r
    if a and (found := _said(a, "concern")):
        known = [y for y in (*r.linked(x.id, "affects", back=True), *r.linked(x.id, "concerns", back=True)) if not _gone(y)]
        if not known:
            yield f"its assessment names a concern ({', '.join(found)}), and no open risk or issue speaks of it"


def _technology_gate(s: State, x: Record) -> Iterator[str]:
    end = x["supported_until"]
    if end and end < s.r.today:
        yield f"the support of its technology ended on {end}"


def _controls_gate(s: State, x: Record) -> Iterator[str]:
    if x["criticality"] not in ("high", "critical"):
        return
    covering = [c for c in s.r.linked(x.id, "covers", back=True) if c.status == "in-operation"]
    if not any("partly" in possible(s.r, c) for c in covering):
        yield f"it is rated {x['criticality']}, and no control on it is shown to work"


def high_findings(s: State, app: str) -> list[tuple[Record, str]]:
    """Open risks above the limit that nobody treats, risks without a rating that counts, and serious issues."""
    r, method, out = s.r, s.risks.method, []
    for x in r.linked(app, "affects", back=True):
        if _gone(x) or method is None:
            continue
        a = s.risks.current(x.id)
        if a is None:
            out.append((x, "has no confirmed rating"))
        elif method.worse(a.residual, method.appetite(x["category"])):
            t = s.risks.treatment(x.id)
            if t is None:
                out.append((x, f"is rated {a.residual}, above the limit, and nothing was agreed about it"))
            elif t.kind == "accept" and not t.accepts(r.today):
                out.append((x, f"is rated {a.residual}, and its acceptance ended on {t.until}"))
    for x in r.linked(app, "concerns", back=True):
        if not _gone(x) and x["severity"] in ("high", "critical"):
            out.append((x, f"is {x['severity']} and {x.status.replace('-', ' ')}"))
    return out


def _risks_gate(s: State, x: Record) -> Iterator[str]:
    yield from (f"the risk '{y.name}' {why}" for y, why in high_findings(s, x.id) if y.kind == "risk")


def _issues_gate(s: State, x: Record) -> Iterator[str]:
    yield from (f"the issue '{y.name}' {why}" for y, why in high_findings(s, x.id) if y.kind == "issue")


def _needed_gate(s: State, x: Record) -> Iterator[str]:
    for y in s.r.linked(x.id, "needs"):
        if y.status not in ("production", "under-review"):
            yield f"it needs '{y.name}', which is {y.status.replace('-', ' ')}"


def _asked_gate(s: State, x: Record) -> Iterator[str]:
    for role in ("business", "application"):
        owner = s.r.owner(x.id, role)
        if owner is None or s.r.records[owner].status != "active":
            yield f"it has no active {role} owner"


def _day_gate(s: State, x: Record) -> Iterator[str]:
    if x["retire_on"] is None:
        yield "no day is on record on which it is to be switched off"


def _unused_gate(s: State, x: Record) -> Iterator[str]:
    yield from still_used(s.r, x.id)


GATES = {
    "asked": _asked_gate, "owners": _owners_gate, "assessed": _assessed_gate, "concerns": _concerns_gate,
    "technology": _technology_gate, "controls": _controls_gate, "risks": _risks_gate, "issues": _issues_gate,
    "needed": _needed_gate, "day": _day_gate, "unused": _unused_gate,
}  # fmt: skip


def obstacles(s: State, app: str, to: str) -> list[str]:
    """What is not in order yet. A step with obstacles cannot be taken, and nobody can wave it through."""
    x = s.r.records[app]
    move = MOVES.get((x.status, to))
    if move is None:
        return [f"from {x.status.replace('-', ' ')} there is no step to {to.replace('-', ' ')}"]
    return [why for gate in move.gates for why in GATES[gate](s, x)]


def steps_from(status: str) -> list[str]:
    return [to for start, to in MOVES if start == status]


# --- what does not fit ------------------------------------------------------


def untested_since(s: State, app: str) -> list[tuple[str, GovRequest]]:
    """Risks and controls that were last looked at before a change of this application."""
    out = {}
    for q in s.r.changes:
        if q.record != app:
            continue
        for id in q.affected:
            x = s.r.records[id]
            if _gone(x):
                continue
            if x.kind == "risk":
                now = s.risks.current(id)
                old = now is not None and now.id <= (q.rated_then or 0)
            else:
                t = latest_test(s.r, id, "operation")
                old = t is not None and t.id <= (q.tested_then or 0)
            if old:
                out[id] = q
    return list(out.items())


def privileged_holders(s: State, app: str) -> dict[str, list[str]]:
    """Who can do something far-reaching in it today, however it arrived: identity, permissions."""
    strong = {p.id for p in s.access.permissions.values() if p.app == app and p.privileged}
    found = {who: sorted(strong & perms.keys()) for who, perms in effective(s.r, s.access).items()}
    return {who: perms for who, perms in sorted(found.items()) if perms}


def application_questions(s: State) -> list[Question]:
    found = [q for x in s.r.of("application") if x.status != "retired" for q in _about(s, x)]
    found += [q for x in s.book.requests if x.status == "open" for q in _about_request(s, x)]
    order = ("contradiction", "overdue", "missing")
    return sorted(found, key=lambda q: (order.index(q.nature), q.record, q.rule, q.what))


def _asked(r: Register, app: str) -> str:
    owner = next((o for role in ("application", "business", "technical") if (o := r.owner(app, role)) in _active(r)), None)
    return r.records[owner].name if owner else "Whoever becomes the owner"


def _about(s: State, x: Record) -> Iterator[Question]:
    r, who = s.r, _asked(s.r, x.id)
    a, w = s.book.current(x.id), s.book.waiting(x.id)
    if w:
        able = _names(r, confirmers(r, w)) or "Nobody is left who can"
        yield Question(
            "assessment-waiting", "missing", x.id,
            f"{r.records[w.person].name} assessed it on {w.day}, and nobody has confirmed it.",
            "One person's view does not count until somebody else has looked at it.", f"{able}: confirm or reject it.",
        )  # fmt: skip
    elif a is None:
        yield Question(
            "not-assessed", "missing", x.id, "Nobody has assessed it.",
            "Not assessed does not mean safe. Nobody knows.", f"{who}: have it assessed.",
        )  # fmt: skip
    if a:
        facts = changed_facts(r, a)
        if links := [k for k in facts if k in ("needs", "providers")]:
            now, added = facts_of(r, x.id), []
            for k in links:
                added += [i for i in now[k] if i not in a.facts.get(k, [])]
            names = _names(r, added)
            yield Question(
                "dependency-not-reviewed", "contradiction", x.id,
                f"It relies on {names}, and its assessment does not know that." if added
                else "It no longer relies on something that its assessment still counts on.",
                "Nobody has asked what happens if this fails.", f"{who}: have it assessed again.", tuple(added),
            )  # fmt: skip
        rest = [why for why in outdated(r, a) if not why.startswith((SPOKEN["needs"], SPOKEN["providers"]))]
        if rest:
            yield Question(
                "assessment-out-of-date", "overdue", x.id, f"It was assessed on {a.day}, but {'; '.join(rest)}.",
                "Decisions would rest on something that is no longer so.", f"{who}: have it assessed again.",
            )  # fmt: skip
        if open_ := _said(a, "unknown"):
            yield Question(
                "assessment-incomplete", "missing", x.id, f"Nobody knows yet: {' '.join(AREAS[k] for k in open_)}",
                "An open answer is neither good nor bad.", f"{who}: find out, then have it assessed again.",
            )  # fmt: skip
    end = x["supported_until"]
    if x["technology"] is None:
        yield Question(
            "technology-unknown", "missing", x.id, "Nobody has recorded what it is built with.",
            "Nobody would notice when its support ends.", f"{who}: record it.",
        )  # fmt: skip
    elif end and end < r.today:
        yield Question(
            "technology-not-supported", "overdue", x.id, f"The support of {x['technology']} ended on {end}.",
            "Weaknesses that are found now are no longer repaired.", f"{who}: plan a change of its technology, or its end.",
        )  # fmt: skip
    elif end and end <= r.today + timedelta(days=ENDS_SOON):
        yield Question(
            "technology-ends-soon", "missing", x.id, f"The support of {x['technology']} ends on {end}.",
            "A replacement takes time, and nothing is planned on record.", f"{who}: plan the change.",
        )  # fmt: skip
    strong = privileged_holders(s, x.id)
    if len(strong) > PRIVILEGED_LIMIT:
        yield Question(
            "too-many-privileged", "contradiction", x.id,
            f"{len(strong)} identities can do something far-reaching in it: {_names(r, strong)}.",
            f"More than {PRIVILEGED_LIMIT} need a reason. Each of them can bypass the normal way of working.",
            f"{who}: say why each one is needed, or have it taken away under Access Governance.", tuple(strong),
        )  # fmt: skip
    if why := list(_controls_gate(s, x)):
        if r.linked(x.id, "covers", back=True):  # if there is none at all, the register asks already
            yield Question(
                "controls-not-shown", "missing", x.id, f"{why[0][:1].upper()}{why[0][1:]}.",
                "Controls that nobody has shown to work protect nobody.", f"{who}: have its controls tested.",
                tuple(c.id for c in r.linked(x.id, "covers", back=True)),
            )  # fmt: skip
    if found := high_findings(s, x.id):
        yield Question(
            "serious-finding-open", "contradiction", x.id,
            " ".join(f"{y.kind.capitalize()} '{y.name}' {why}." for y, why in found),
            "It is known, and nobody has decided what to do.", f"{who}: have it decided.", tuple(y.id for y, _ in found),
        )  # fmt: skip
    if old := untested_since(s, x.id):
        yield Question(
            "not-looked-at-since-change", "overdue", x.id,
            f"It was changed ({sentence_of(r, old[-1][1])}), and {_names(r, [i for i, _ in old])} "
            f"{'was' if len(old) == 1 else 'were'} last looked at before that.",
            "What was found out then may no longer be true.", f"{who}: have it looked at again.", tuple(i for i, _ in old),
        )  # fmt: skip
    if x["retire_on"] and x["retire_on"] < r.today:
        yield Question(
            "retirement-late", "overdue", x.id, f"It was to be switched off on {x['retire_on']}.",
            "Every day it runs, somebody has to look after it.", f"{who}: switch it off, or agree on a new day.",
        )  # fmt: skip
    elif x["retire_on"] and x["retire_on"] <= r.today + timedelta(days=ENDS_SOON) and x.status != "retiring":
        yield Question(
            "retirement-near", "missing", x.id,
            f"It is to be switched off on {x['retire_on']}, and nobody has agreed to that yet.",
            "Whoever relies on it needs time to find a replacement.", f"{who}: ask for the step 'Plan its end'.",
        )  # fmt: skip
    elif x.status == "retiring" and (used := still_used(r, x.id)):
        yield Question(
            "retiring-but-used", "contradiction", x.id,
            f"It is to be switched off on {x['retire_on']}, but {'; '.join(used)}.",
            "Whoever relies on it would be left without it.", f"{who}: agree with them on a replacement.",
        )  # fmt: skip


def request_text(r: Register, q: GovRequest) -> str:
    """What somebody asks for, in one sentence."""
    name = r.records[q.record].name
    if q.kind == "move":
        return f"{name}: {q.before.replace('-', ' ')}, then {q.topic.replace('-', ' ')}"
    if q.kind == "change":
        text = sentence(r, Change(q.record, q.topic, q.value)) if q.status == "open" else sentence_of(r, q)
        return f"{name}: {text}"
    role = "line manager" if q.topic == LINE else f"{q.topic} owner"
    old = r.records[q.before].name if q.before else "nobody"
    return f"{name}: new {role}, {old}, then {r.records[q.value].name}"


def _about_request(s: State, q: GovRequest) -> Iterator[Question]:
    r, able = s.r, voices(s.r, q)
    missing = [n for n in needs(r, q) if n.given is None and not n.able]
    yield Question(
        "request-waiting", "missing", q.record,
        f"{r.records[q.person].name} asked on {q.day}: {request_text(r, q)}.",
        "Nothing has changed yet. It waits until everybody who is needed has agreed.",
        f"{_names(r, able) or 'Nobody is left who can agree'}: agree or refuse."
        + (f" Nobody can speak for this yet: {missing[0].why.lower()}." if missing and able else ""),
    )  # fmt: skip


def may_have_manager(x: Record) -> bool:
    return x.kind == "identity" and x["type"] in PEOPLE
