"""Open questions: what the records do not say, what is out of date, and what contradicts itself.

An open question is not a finding. "Nobody has shown that this control works" is something else than "this control failed",
and nothing here may be worded as if it were the same.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass

from .model import KINDS, Record, Register

# missing: not on record. overdue: a date has passed. contradiction: two records do not fit together
NATURES = ("missing", "overdue", "contradiction")


@dataclass(frozen=True)
class Question:
    rule: str
    nature: str
    record: str
    what: str
    why: str  # why it matters
    next: str  # who should do what
    involved: tuple[str, ...] = ()  # other records this rests on


Rule = Callable[[Register], Iterator[Question]]
RULES: dict[str, Rule] = {}


def rule(function: Rule) -> Rule:
    RULES[function.__name__.replace("_", "-")] = function
    return function


def _name(r: Register, id: str | None) -> str:
    return r.records[id].name if id else "nobody"


def _answerable(r: Register, record: Record) -> str:
    """Who is asked to act: the first role that is filled."""
    owner = next((o for role in r.roles(record) if (o := r.owner(record.id, role))), None)
    return _name(r, owner) if owner else "whoever becomes the owner"


def _words(code: str) -> str:
    return code.replace("-", " ")


def _gone(record: Record) -> bool:
    return record.status in ("closed", "retired", "left", "ended", "rejected")


TO_SETTLE = {
    "requested": "provide the evidence",
    "submitted": "have somebody else review the evidence",
    "under-review": "finish the review",
    "incomplete": "provide the missing part",
    "rejected": "provide evidence that answers the objection",
    "expired": "provide evidence for a newer period",
}


def control_standing(r: Register, control: Record) -> tuple[str, list[Record]]:
    """What the evidence allows one to say today: 'evidence accepted', 'evidence not settled' or 'no evidence'.

    Deliberately not 'effective' or 'failed'. That takes a test of the control: see `controls/rules.py`.
    """
    found = r.linked(control.id, "shows", back=True)
    if not found:
        return "no evidence", []
    accepted = [e for e in found if e.state(r.today) == "accepted"]
    return ("evidence accepted" if accepted else "evidence not settled"), found


@rule
def no_owner(r):
    for x in r.records.values():
        for role in r.roles(x) if not _gone(x) else ():
            owner = r.owner(x.id, role)
            if owner is None:
                yield Question(
                    "no-owner",
                    "missing",
                    x.id,
                    f"No {role} owner is on record.",
                    "Without an accountable person nobody can decide, approve or be asked.",
                    f"Name the {role} owner.",
                )
            elif r.records[owner].status != "active":
                yield Question(
                    "no-owner",
                    "contradiction",
                    x.id,
                    f"The {role} owner, {_name(r, owner)}, is no longer active ({r.records[owner].status}).",
                    "The record names somebody who cannot act any more.",
                    f"Transfer the {role} ownership.",
                    (owner,),
                )


@rule
def risk_without_control(r):
    for x in r.of("risk"):
        controls = [c for c in r.linked(x.id, "mitigates", back=True) if c.status != "retired"]
        if not _gone(x) and not controls:
            yield Question(
                "risk-without-control",
                "missing",
                x.id,
                "No control is connected to this risk.",
                "Either nothing is done about it, or the connection was never recorded. The records cannot tell which.",
                f"{_answerable(r, x)}: name the controls, or decide how the risk is treated.",
            )


@rule
def risk_without_target(r):
    for x in r.of("risk"):
        if not _gone(x) and not r.linked(x.id, "affects"):
            yield Question(
                "risk-without-target",
                "missing",
                x.id,
                "It is not connected to anything it would affect.",
                "Its consequence for the business cannot be followed.",
                f"{_answerable(r, x)}: connect what it would affect.",
            )


@rule
def control_not_shown(r):
    for x in r.of("control"):
        if x.status != "in-operation":
            continue
        standing, found = control_standing(r, x)
        if standing == "no evidence":
            yield Question(
                "control-not-shown",
                "missing",
                x.id,
                "Nothing on record shows whether this control works.",
                "That does not mean that it failed. It means that nobody can rely on it yet.",
                f"{_answerable(r, x)}: provide {x['evidence_needed'][:1].lower() + x['evidence_needed'][1:]}",
            )
        elif standing == "evidence not settled":
            states = ", ".join(f"{e.name}: {_words(e.state(r.today))}" for e in found)
            yield Question(
                "control-not-shown",
                "missing",
                x.id,
                f"There is evidence, but none that counts today ({states}).",
                "The control can be called neither working nor failed until the evidence is complete and accepted.",
                " ".join(f"{_answerable(r, e)}: {TO_SETTLE[e.state(r.today)]}." for e in found),
                tuple(e.id for e in found),
            )


@rule
def control_without_purpose(r):
    for x in r.of("control"):
        if not _gone(x) and not r.linked(x.id, "mitigates"):
            yield Question(
                "control-without-purpose",
                "missing",
                x.id,
                "It is not connected to any risk.",
                "Its effort cannot be justified, and its failure would not be noticed anywhere.",
                f"{_answerable(r, x)}: say which risk it reduces.",
            )


@rule
def application_not_covered(r):
    for x in r.of("application"):
        if not _gone(x) and x["criticality"] in ("high", "critical") and not r.linked(x.id, "covers", back=True):
            yield Question(
                "application-not-covered",
                "missing",
                x.id,
                f"It is rated {x['criticality']}, and no control is performed on it.",
                "Important systems are expected to have controls.",
                f"{_answerable(r, x)}: connect or introduce controls.",
            )


@rule
def application_without_service(r):
    for x in r.of("application"):
        if x.status == "production" and not r.linked(x.id, "supports"):
            needed = r.linked(x.id, "needs", back=True)
            if not needed:
                yield Question(
                    "application-without-service",
                    "missing",
                    x.id,
                    "No business service and no other application needs it.",
                    "Either it can be switched off, or its importance is unknown.",
                    f"{_answerable(r, x)}: connect the service, or plan its retirement.",
                )


@rule
def account_without_application(r):
    for x in r.of("identity"):
        if r.roles(x) and not _gone(x) and not r.linked(x.id, "uses") and not r.linked(x.id, "runs-as", back=True):
            yield Question(
                "account-without-application",
                "missing",
                x.id,
                "It is active, but no application is connected to it.",
                "Accounts that nobody needs are an easy way in.",
                f"{_answerable(r, x)}: say what it is for, or retire it.",
            )


@rule
def exception_expired(r):
    for x in r.of("exception"):
        if x.state(r.today) != "expired":
            continue
        risks = [k for k in r.linked(x.id, "leaves-open") if k.status != "closed"]
        helpers = r.linked(x.id, "compensated-by")
        shown = [c.name for c in helpers if control_standing(r, c)[0] == "evidence accepted"]
        exposure = f"The exposure remains: {', '.join(k.name for k in risks)}." if risks else "No open risk is connected to it."
        helping = (
            f"Of {len(helpers)} compensating control{'s' * (len(helpers) != 1)}, {len(shown)} "
            f"{'has' if len(shown) == 1 else 'have'} accepted evidence."
            if helpers
            else "No compensating control is on record."
        )
        yield Question(
            "exception-expired",
            "overdue",
            x.id,
            f"The permission ended after {x['expires']}. {exposure} {helping}",
            "From that day on, the departure from the rule is no longer allowed. It is not renewed by silence.",
            f"{_answerable(r, x)}: solve the cause, or request a new exception that somebody else decides on.",
            tuple(k.id for k in (*risks, *helpers)),
        )


@rule
def exception_not_backed(r):
    for x in r.of("exception"):
        if x.state(r.today) != "approved":
            continue
        if x["approved_by"] is None:
            yield Question(
                "exception-not-backed",
                "contradiction",
                x.id,
                "It is marked as approved, but nobody is named who approved it.",
                "An approval without a person cannot be relied on.",
                "Find the approval, or treat the exception as not approved.",
            )
        if not r.linked(x.id, "compensated-by"):
            yield Question(
                "exception-not-backed",
                "missing",
                x.id,
                "No compensating control is on record.",
                "While the exception lasts, nothing known reduces the exposure.",
                f"{_answerable(r, x)}: name a compensating control, or state why none is needed.",
            )


@rule
def issue_overdue(r):
    for x in r.of("issue"):
        if x.status != "closed" and x["due"] and x["due"] < r.today:
            yield Question(
                "issue-overdue",
                "overdue",
                x.id,
                f"It was due on {x['due']} and is {_words(x.status)}.",
                "A passed date means that the plan did not hold. The problem is still there.",
                f"{_answerable(r, x)}: solve it, or agree on a new date with a reason.",
            )


@rule
def issue_unconnected(r):
    for x in r.of("issue"):
        if x.status != "closed" and not r.linked(x.id, "concerns"):
            yield Question(
                "issue-unconnected",
                "missing",
                x.id,
                "It is not connected to a control, application or risk.",
                "Nobody can see what it endangers.",
                f"{_answerable(r, x)}: connect it.",
            )


@rule
def third_party_unused(r):
    for x in r.of("third-party"):
        used = r.linked(x.id, "provides") or r.linked(x.id, "involves", back=True) or r.linked(x.id, "works-for", back=True)
        if x.status == "active" and not used:
            yield Question(
                "third-party-unused",
                "missing",
                x.id,
                "Nothing on record depends on this active third party.",
                "Either the contract is not needed, or a dependency is unknown.",
                f"{_answerable(r, x)}: connect what it delivers.",
            )


@rule
def project_without_scope(r):
    for x in r.of("project"):
        if not _gone(x) and not r.linked(x.id, "changes"):
            yield Question(
                "project-without-scope",
                "missing",
                x.id,
                "No application is connected to it.",
                "What it would change, and for whom, cannot be assessed.",
                f"{_answerable(r, x)}: connect the applications.",
            )


@rule
def guess_not_confirmed(r):
    for link in r.links:
        if link.basis == "inferred":
            says = r.relation(link).says
            yield Question(
                "guess-not-confirmed",
                "missing",
                link.source,
                f"That it {says} {_name(r, link.target)} is only a guess{f': {link.note}' if link.note else ''}.",
                "Conclusions that rest on it are marked as uncertain.",
                f"{_answerable(r, r.records[link.source])}: confirm or end the connection.",
                (link.target,),
            )


def open_questions(register: Register) -> list[Question]:
    """Contradictions and passed dates first, because they say something definite."""
    found = [q for check in RULES.values() for q in check(register)]
    order = ("contradiction", "overdue", "missing")
    kinds = list(KINDS)
    return sorted(
        found, key=lambda q: (order.index(q.nature), kinds.index(register.records[q.record].kind), q.record, q.rule, q.what)
    )
