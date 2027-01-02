"""Who may do what with a risk, whether its rating still counts, and what should happen next. Pure functions."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta

from ..access.model import Book
from ..access.rules import access_questions
from ..applications.impact import sentence_of
from ..controls.rules import design, operation, possible, summary
from ..model import ACCOUNTABLE, Record, Register
from ..questions import Question
from ..trace import trace
from .method import OWNER, Judged, Method, Rating, rate
from .model import Action, Assessment, RiskBook, Treatment

# --- controls ---------------------------------------------------------------


def working_controls(r: Register, risk: str) -> list[Record]:
    """Only controls that are performed. A planned one lowers nothing."""
    return [c for c in r.linked(risk, "mitigates", back=True) if c.status == "in-operation"]


def may_conclude(r: Register, control: Record) -> tuple[str, ...]:
    """The tests of the control decide. A person may trust it less than they do, but never more."""
    return possible(r, control)


def as_of_today(r: Register, a: Assessment) -> tuple[list[Judged], list[str]]:
    """The judgements of an assessment, as far as they can still be relied on, and what has changed since."""
    now, out, changes = {c.id: c for c in working_controls(r, a.risk)}, [], []
    for j in a.controls:
        c = now.pop(j.control, None)
        if c is None:
            changes.append(f"{j.name} is no longer a control in operation for this risk")
        elif j.conclusion not in may_conclude(r, c):
            changes.append(
                f"{j.name} was judged '{j.conclusion.replace('-', ' ')}', and that no longer counts ({summary(r, c)})"
            )
            out.append(replace(j, conclusion=may_conclude(r, c)[0]))
        else:
            out.append(j)
    for c in now.values():
        changes.append(f"{c.name} was added and has not been judged")
        out.append(Judged(c.id, c.name, c["nature"], "not-shown"))
    return out, changes


@dataclass(frozen=True)
class Today:
    """What the same judgements would give now. Nobody has confirmed it, so it replaces nothing."""

    rating: Rating | None  # empty if the scales have changed, so the old judgements no longer fit
    outdated: tuple[str, ...]  # why somebody has to look again. Empty: the confirmed rating still counts


def today(r: Register, book: RiskBook, a: Assessment) -> Today:
    method, old = book.method, book.methods[a.method]
    controls, changes = as_of_today(r, a)
    if a.method != method.version:
        changes.append(f"it was rated with version {a.method} of the method, while version {method.version} applies")
    if a.category != (category := r.records[a.risk]["category"]):
        changes.append(f"its category was {a.category.replace('-', ' ')} then, and is {category.replace('-', ' ')} now")
    for q in r.changes:
        if a.risk in q.affected and a.id <= (q.rated_then or 0):
            changes.append(f"{r.records[q.record].name} was changed on {q.closed_on} ({sentence_of(r, q)})")
    days = old["review_days"][a.residual]
    if a.decided_on and (due := a.decided_on + timedelta(days=days)) < r.today:
        changes.append(f"a risk rated {a.residual} is looked at again after {days} days, which was on {due}")
    same = all(old[k] == method[k] for k in ("likelihood", "impact", "areas"))
    return Today(rate(method, a.likelihood, a.impacts, controls) if same else None, tuple(changes))


# --- people -----------------------------------------------------------------


def _people(r: Register, method: Method, groups: list[str], risk: str) -> set[str]:
    """Active people of these departments. `risk-owner` stands for the owner of this risk."""
    found = {x.id for x in r.of("identity") if x["type"] in ACCOUNTABLE and x.status == "active" and x["department"] in groups}
    owner = r.owner(risk, "risk")
    if OWNER in groups and owner and r.records[owner].status == "active":
        found.add(owner)
    return found


def confirmers(r: Register, method: Method, a: Assessment) -> list[str]:
    """Who may confirm an assessment: the risk owner, or security and risk. Never the person who made it."""
    return sorted(_people(r, method, [OWNER, *method["second_line"]], a.risk) - {a.person})


def treatment_deciders(r: Register, method: Method, t: Treatment) -> list[str]:
    """The worse the rating, the fewer may accept it. Every other treatment is agreed like an assessment."""
    groups = method["accept"].get(t.rating, {"by": []})["by"] if t.kind == "accept" else [OWNER, *method["second_line"]]
    return sorted(_people(r, method, groups, t.risk) - {t.proposed_by})


def finishers(r: Register, method: Method, risk: str, action: Action) -> list[str]:
    able = _people(r, method, [OWNER, *method["second_line"]], risk)
    return sorted(able | ({action.owner} if r.records[action.owner].status == "active" else set()))


def closers(r: Register, book: RiskBook, risk: str) -> list[str]:
    """Somebody from security or risk who neither owns the risk, rated it, nor worked on it."""
    a = book.current(risk)
    worked = {x.owner for t in book.treatments if t.risk == risk for x in t.actions}
    worked |= {x.done_by for t in book.treatments if t.risk == risk for x in t.actions}
    return sorted(_people(r, book.method, book.method["second_line"], risk) - worked - {r.owner(risk, "risk"), a and a.person})


def closing_obstacles(r: Register, book: RiskBook, risk: str) -> list[str]:
    """A risk is closed because it was shown to be small enough. Never because work was done or it was accepted."""
    x, a, method, t = r.records[risk], book.current(risk), book.method, book.treatment(risk)
    if x.status == "closed":
        return ["it is already closed"]
    if a is None:
        return ["it has no confirmed rating"]
    out = [f"the rating is out of date: {why}" for why in today(r, book, a).outdated]
    appetite = method.appetite(x["category"])
    if method.worse(a.residual, appetite):
        out.append(f"it is still rated {a.residual}, and the limit is {appetite}")
    if book.waiting(risk):
        out.append("a newer assessment waits to be confirmed")
    if book.proposal(risk):
        out.append("a proposed treatment has not been decided")
    if t and any(x.done_on is None for x in t.actions):
        out.append("not every action is done")
    if book.done_since(risk):
        out.append("it has not been assessed again since the last action was done")
    return out


# --- what does not fit ------------------------------------------------------


def _escalation(method: Method, since: date, rating: str, day: date) -> str:
    days = method["escalate_days"].get(rating, 1)
    late = (day - since).days
    if late <= days:
        return f"If nothing is decided by {since + timedelta(days=days)}, it goes to {method['escalate_to']}."
    return f"Escalate to {method['escalate_to']}: {late} days have passed, and the method allows {days}."


def waiting_since(r: Register, book: RiskBook, risk: str) -> dict[str, date]:
    """Since when the bank owes this risk a step: a decision, an end to an acceptance, or work that was promised."""
    a, t, p = book.current(risk), book.treatment(risk), book.proposal(risk)
    if a is None:
        return {}
    out = {}
    if p:
        out["treatment-waiting"] = p.proposed_on
    elif t is None and book.method.worse(a.residual, book.method.appetite(r.records[risk]["category"])):
        out["no-treatment"] = a.decided_on
    if t and t.kind == "accept" and t.until < r.today:
        out["acceptance-expired"] = t.until
    if late := [x.due for x in t.actions if x.done_on is None and x.due < r.today] if t else []:
        out["action-overdue"] = min(late)
    return out


def escalated(r: Register, book: RiskBook, risk: str) -> bool:
    """Whether the bank has waited longer than its own method allows."""
    since = waiting_since(r, book, risk)
    return any(
        (r.today - day).days > book.method["escalate_days"].get(book.current(risk).residual, 1) for day in since.values()
    )


def risk_questions(r: Register, book: RiskBook) -> list[Question]:
    found = [q for x in r.of("risk") if book.method for q in _about(r, book, x)]
    order = ("contradiction", "overdue", "missing")
    return sorted(found, key=lambda q: (order.index(q.nature), q.record, q.rule, q.what))


def _about(r: Register, book: RiskBook, x: Record) -> Iterator[Question]:
    a, t, p, method, day = book.current(x.id), book.treatment(x.id), book.proposal(x.id), book.method, r.today
    since = waiting_since(r, book, x.id)
    owner = r.owner(x.id, "risk")
    name = r.records[owner].name if owner else "whoever becomes the owner"
    if w := book.waiting(x.id):
        yield Question(
            "assessment-waiting",
            "missing",
            x.id,
            f"{r.records[w.person].name} rated it {w.residual} on {w.day}, and nobody has confirmed it.",
            "One person's judgement does not count until somebody else has looked at it.",
            f"{' or '.join(r.records[p].name for p in confirmers(r, method, w)) or 'Nobody is left who can'}: "
            "confirm or reject it.",
        )
    elif a is None:
        yield Question(
            "not-assessed",
            "missing",
            x.id,
            "It has no rating.",
            "Not assessed does not mean small. Nobody knows how big it is.",
            f"{name}: have it assessed.",
        )
    if a is None or x.status == "closed":
        return
    now = today(r, book, a)
    if now.outdated:
        would = f" The same judgements would give {now.rating.residual} today." if now.rating else ""
        yield Question(
            "rating-out-of-date",
            "overdue",
            x.id,
            f"It is rated {a.residual}, but {'; '.join(now.outdated)}.{would}",
            "Decisions would rest on something that is no longer so.",
            "Assess it again.",
            tuple(j.control for j in a.controls),
        )
    appetite = method.appetite(x["category"])
    size = f"It is rated {a.residual}, and the limit for {x['category'].replace('-', ' ')} is {appetite}."
    if "no-treatment" in since:
        yield Question(
            "no-treatment",
            "contradiction",
            x.id,
            f"{size} Nothing has been decided about it.",
            "A known risk above the limit needs a decision, even if the decision is to live with it for a while.",
            _escalation(method, a.decided_on, a.residual, day),
        )
    if p:
        can = " or ".join(r.records[p].name for p in treatment_deciders(r, method, p)) or "nobody"
        yield Question(
            "treatment-waiting",
            "missing",
            x.id,
            f"To {p.kind} it was proposed on {p.proposed_on}. It can be decided by {can}.",
            "Until then, nothing new has been decided.",
            _escalation(method, p.proposed_on, a.residual, day),
        )
    if "acceptance-expired" in since:
        yield Question(
            "acceptance-expired",
            "overdue",
            x.id,
            f"It was accepted until {t.until}. It is still there, and still rated {a.residual}.",
            "An acceptance ends by itself and is never renewed by silence.",
            f"{name}: reduce it, or ask for a new decision. {_escalation(method, t.until, a.residual, day)}",
        )
    if t:
        for action in t.actions:
            if action.done_on is None and action.due < day:
                yield Question(
                    "action-overdue",
                    "overdue",
                    x.id,
                    f"'{action.what}' was due on {action.due}.",
                    "Until it is done, the risk is as big as before.",
                    f"{r.records[action.owner].name}: finish it. {_escalation(method, action.due, a.residual, day)}",
                    (action.owner,),
                )
        if book.done_since(x.id) and all(y.done_on for y in t.actions) and book.waiting(x.id) is None:
            yield Question(
                "reduction-not-shown",
                "missing",
                x.id,
                "All actions are done, and it has not been rated again since.",
                "Finished work is not the same as a smaller risk.",
                "Assess it again, with evidence for the controls.",
            )


# --- where a risk comes from, and what to do --------------------------------


@dataclass(frozen=True)
class Concern:
    """Something access governance has found, and the open risks that already speak of this identity."""

    question: Question
    risks: tuple[str, ...]


def concerns(r: Register, access: Book) -> list[Concern]:
    out = []
    for q in access_questions(r, access):
        known = tuple(x.id for x in r.linked(q.record, "affects", back=True) if x.status != "closed")
        out.append(Concern(q, known))
    return out


def reach(r: Register, risk: str) -> list[tuple[Record, tuple[str, ...], bool]]:
    """Applications and business services it could touch, each with the route in names, and whether the route is certain."""
    out = []
    for found in trace(r, risk):
        x = r.records[found.id]
        if x.kind in ("application", "service"):
            names = tuple(r.records[s.link.source if s.against else s.link.target].name for s in found.steps)
            out.append((x, names, found.certain))
    return out


@dataclass(frozen=True)
class Advice:
    what: str
    would_give: str | None  # the rating, if this were done and shown to work. Calculated, not promised


def advice(r: Register, book: RiskBook, access: Book, risk: str) -> list[Advice]:
    """Suggestions from rules. Nobody is bound by them, and none of them changes a rating."""
    a, out = book.current(risk), []
    touched = {x.id for x in r.linked(risk, "affects")}
    for q in access_questions(r, access):
        if q.record in touched:
            out.append(Advice(f"{r.records[q.record].name}: {q.next}", None))
    now = today(r, book, a) if a else None
    controls = as_of_today(r, a)[0] if a else []

    def with_working(c: Record) -> str | None:
        if not now or not now.rating:
            return None
        better = [j for j in controls if j.control != c.id] + [Judged(c.id, c.name, c["nature"], "effective")]
        return rate(book.method, a.likelihood, a.impacts, better).residual

    for c in r.linked(risk, "mitigates", back=True):
        if c.status == "proposed":
            out.append(Advice(f"Put '{c.name}' into operation, and show that it works", with_working(c)))
        elif c.status == "in-operation" and "effective" not in may_conclude(r, c):
            todo = (operation(r, c).next or design(r, c).next).rstrip(".")
            out.append(Advice(f"Show that '{c.name}' works. {todo}", with_working(c)))
    if not r.linked(risk, "mitigates", back=True):
        out.append(Advice("Name or introduce a control. None is connected", None))
    return out
