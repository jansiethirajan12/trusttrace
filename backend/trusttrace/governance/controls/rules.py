"""What the tests and the evidence allow one to say about a control, who may do what, and what does not fit. Pure functions."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

from ..model import ACCOUNTABLE, Record, Register
from ..questions import TO_SETTLE, Question
from .model import COUNTS_FOR, DESIGN, DESIGN_QUESTIONS, OPERATION, TOLERATED, Conclusion, ControlBook, ControlTest

SECOND_LINE = ("Information Security", "Technology Risk")
LOCKED = ("objective", "nature", "frequency")  # if one of these changes, the design has to be looked at again


def tests_of(r: Register, control: str, aspect: str) -> list[ControlTest]:
    return [t for t in r.tests if t.control == control and t.aspect == aspect]


def latest(r: Register, control: str, aspect: str) -> ControlTest | None:
    """The newest confirmed test. An older, better result does not count any more."""
    return next((t for t in reversed(tests_of(r, control, aspect)) if t.confirmed), None)


def waiting(r: Register, control: str, aspect: str) -> ControlTest | None:
    return next((t for t in tests_of(r, control, aspect) if t.confirmed is None), None)


def described(control: Record) -> dict:
    return {k: control[k] for k in LOCKED}


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def _plural(n: int, one: str) -> str:
    return f"{n} {one}{'s' * (n != 1)}"


# --- the two conclusions ----------------------------------------------------


def design(r: Register, control: Record) -> Conclusion:
    t = latest(r, control.id, "design")
    if t is None:
        return Conclusion("not-assessed", ("Nobody has assessed the design.",), "Assess the design.")
    return judge_design(r, control, t)


def judge_design(r: Register, control: Record, t: ControlTest) -> Conclusion:
    if t.described != described(control):
        changed = " and ".join(k for k in LOCKED if t.described.get(k) != control[k])
        return Conclusion(
            "outdated", (f"Its {changed} changed since the design was assessed.",), "Assess the design again.", t.id
        )
    if r.today > t.day + timedelta(days=COUNTS_FOR["design"]):
        return Conclusion("outdated", (f"The design was last assessed on {t.day}.",), "Assess the design again.", t.id)
    no = [k for k in DESIGN_QUESTIONS if t.answers[k]["answer"] == "no"]
    open_ = [k for k in DESIGN_QUESTIONS if t.answers[k]["answer"] == "unknown"]

    def said(keys: list[str], word: str) -> tuple[str, ...]:
        return tuple(f"{DESIGN_QUESTIONS[k]} {word}: {t.answers[k]['reason']}" for k in keys)

    if no:
        why = said(no, "No")
        return Conclusion("inadequate", why, "Change the control so that this is solved, then assess the design again.", t.id)
    if open_:
        return Conclusion("unclear", said(open_, "Nobody knows"), "Find out, then assess the design again.", t.id)
    return Conclusion("adequate", ("All five questions about the design were answered with yes.",), None, t.id, True)


def operation(r: Register, control: Record) -> Conclusion:
    """Five different answers besides 'works': failed, evidence missing or incomplete, not tested enough, not verified."""
    if control.status != "in-operation":
        said = "It is only planned." if control.status == "proposed" else "It is no longer performed."
        return Conclusion("not-in-use", (said,), "Put it into operation." if control.status == "proposed" else None)
    t = latest(r, control.id, "operation")
    if t is not None:
        return judge_operation(r, control, t)
    found = r.linked(control.id, "shows", back=True)
    if not found:
        need = _lower(control["evidence_needed"])
        return Conclusion("missing", ("It was never tested, and there is no evidence.",), f"Ask for evidence: {need}.")
    return _about_evidence(r, found) or Conclusion(
        "too-few",
        ("There is accepted evidence, but nobody has tested with it whether the control works.",),
        "Test the operation.",
    )


def judge_operation(r: Register, control: Record, t: ControlTest) -> Conclusion:
    """A shown failure comes first: no missing paper can make it disappear. Success needs everything else to be in order."""
    period = f"{t.period_start} to {t.period_end}"
    numbers = f"Looked at {t.sample} of {_plural(t.population, 'case')} from {period}: {t.passed} as intended, "
    numbers += f"{t.failed} not, {t.unknown} without proof."

    def answer(code: str, why: list[str], next_: str | None) -> Conclusion:
        return Conclusion(code, (numbers, *why), next_, t.id, code == "effective")

    share = t.failed / t.sample if t.sample else 0
    if share > TOLERATED:
        why = f"{t.failed} of {t.sample} went wrong. At most {TOLERATED:.0%} is tolerated."
        return answer("failed", [why, t.finding], "Raise an issue, put it right, then test again.")
    evidence = [r.records[e] for e in t.evidence]
    if not evidence:
        need = _lower(control["evidence_needed"])
        return answer("missing", ["No evidence belongs to this test."], f"Ask for evidence: {need}.")
    if t.unknown:
        why = f"For {_plural(t.unknown, 'case')} nothing shows what happened. That is neither a success nor a failure."
        to_do = " ".join(_steps(r, [e for e in evidence if e.state(r.today) != "accepted"]))
        return answer("incomplete", [why], to_do or "Get the missing part, then test again.")
    if open_ := _about_evidence(r, evidence, all_needed=True):
        return answer(open_.code, list(open_.why), open_.next)
    if gap := _not_covered(t, evidence):
        why = f"No evidence belongs to {gap[0]} to {gap[1]}, which is part of the tested period."
        return answer("incomplete", [why], "Get evidence for that time, then test again.")
    if r.today > t.period_end + timedelta(days=COUNTS_FOR["operation"]):
        return answer("unverified", [f"The period ended more than {COUNTS_FOR['operation']} days ago."], "Test a newer period.")
    if t.way == "inquiry":
        return answer(
            "too-few", ["People were only asked. That alone does not show it."], "Look at records, or watch it being done."
        )
    if t.sample < t.needed:
        why = f"{t.needed} had to be looked at, for a control that is done {_often(control['frequency'])}."
        return answer("too-few", [why], f"Look at {_plural(t.needed - t.sample, 'more case')}.")
    if t.failed:
        why = f"{t.failed} of {t.sample} went wrong, which is within the {TOLERATED:.0%} that are tolerated."
        return answer("partly", [why, t.finding], "Find out why it went wrong.")
    return answer("effective", ["Enough cases, all as intended, and the evidence was accepted."], None)


def _not_covered(t: ControlTest, evidence: list[Record]) -> tuple[date, date] | None:
    """The first days of the tested period that no evidence speaks about."""
    day = t.period_start
    for start, end in sorted((e["period_start"], e["period_end"]) for e in evidence if e["period_start"] and e["period_end"]):
        if start > day:
            return day, min(start - timedelta(days=1), t.period_end)
        day = max(day, end + timedelta(days=1))
        if day > t.period_end:
            return None
    return day, t.period_end


def _often(frequency: str) -> str:
    return "for each event" if frequency == "per-event" else frequency


def _steps(r: Register, evidence: list[Record]) -> list[str]:
    def who(e: Record) -> str:
        owner = r.owner(e.id, "evidence")
        return r.records[owner].name if owner else "Whoever becomes the owner"

    return [f"{who(e)}: {TO_SETTLE[e.state(r.today)]} ({e.name})." for e in evidence if e.state(r.today) in TO_SETTLE]


def _about_evidence(r: Register, evidence: list[Record], all_needed: bool = False) -> Conclusion | None:
    """Nothing, if the evidence can be relied on. Without a test one accepted piece is enough to start testing."""
    states = {e.id: e.state(r.today) for e in evidence}
    bad = [e for e in evidence if states[e.id] != "accepted"]
    if not bad or (not all_needed and len(bad) < len(evidence)):
        return None
    why = ", ".join(f"{e.name}: {states[e.id].replace('-', ' ')}" for e in bad)
    found = set(states[e.id] for e in bad)
    code = "incomplete" if "incomplete" in found else "missing" if found == {"requested"} else "unverified"
    return Conclusion(code, (f"The evidence does not count today ({why}).",), " ".join(_steps(r, bad)))


def possible(r: Register, control: Record) -> tuple[str, ...]:
    """What an assessment of a risk may say about this control. More careful than the tests is allowed, more hopeful is not."""
    works = operation(r, control).code
    if works == "failed":
        return ("failed",)
    if works not in ("effective", "partly") or not design(r, control).good:
        return ("not-shown",)
    return ("effective", "partly", "not-shown") if works == "effective" else ("partly", "not-shown")


def summary(r: Register, control: Record) -> str:
    """Both answers in one sentence, never melted into one word."""
    return f"Design: {DESIGN[design(r, control).code]}. Operation: {OPERATION[operation(r, control).code]}"


# --- people -----------------------------------------------------------------


def _active(r: Register) -> list[Record]:
    return [x for x in r.of("identity") if x["type"] in ACCOUNTABLE and x.status == "active"]


def _second_line(r: Register) -> set[str]:
    return {x.id for x in _active(r) if x["department"] in SECOND_LINE}


def testers(r: Register, control: str) -> list[str]:
    """Everybody except the person whose work is tested."""
    return sorted({x.id for x in _active(r)} - {r.owner(control, "control")})


def deciders_of(r: Register, t: ControlTest) -> list[str]:
    """Security or risk, but neither the tester nor the owner of the control."""
    return sorted(_second_line(r) - {t.person, r.owner(t.control, "control")})


def submitters(r: Register, evidence: str) -> list[str]:
    owner = r.owner(evidence, "evidence")
    return [owner] if owner and r.records[owner].status == "active" else []


def reviewers(r: Register, evidence: str, submission_by: str | None) -> list[str]:
    """Security or risk, but nobody who handed it in, answers for it, or owns the control that it speaks for."""
    owners = {r.owner(c.id, "control") for c in r.linked(evidence, "shows")}
    return sorted(_second_line(r) - owners - {submission_by, r.owner(evidence, "evidence")})


def switchers(r: Register, control: str) -> list[str]:
    """Who may put a control into operation or retire it."""
    return sorted(_second_line(r) - {r.owner(control, "control")})


def issue_closers(r: Register, book: ControlBook, issue: str) -> list[str]:
    """Somebody from security or risk who neither answers for it, nor repaired it, nor owns the control."""
    fix, owners = book.fix(issue), {r.owner(c.id, "control") for c in controls_of(r, issue)}
    return sorted(_second_line(r) - owners - {r.owner(issue, "issue"), fix and fix.person})


# --- deficiencies -----------------------------------------------------------


def controls_of(r: Register, issue: str) -> list[Record]:
    return [x for x in r.linked(issue, "concerns") if x.kind == "control"]


def issues_of(r: Register, control: str) -> list[Record]:
    return [x for x in r.linked(control, "concerns", back=True) if x.kind == "issue"]


def aspect_of(r: Register, issue: str) -> str:
    """What has to be tested again. An issue that did not come from a test is about the operation."""
    return next((t.aspect for t in reversed(r.tests) if t.issue == issue), "operation")


def deficient(r: Register, t: ControlTest) -> bool:
    """A confirmed test that found something wrong. Missing proof is not a deficiency of the control by itself."""
    if not t.confirmed:
        return False
    if t.aspect == "design":
        return any(a["answer"] == "no" for a in t.answers.values())
    return bool(t.failed)


def issue_obstacles(r: Register, book: ControlBook, issue: str) -> list[str]:
    """A deficiency is closed because a later test shows that it is gone. Never because somebody says so."""
    x, fix = r.records[issue], book.fix(issue)
    if x.status == "closed":
        return ["it is already closed"]
    if fix is None:
        return ["nobody has said that it was put right"]
    aspect, out = aspect_of(r, issue), []
    for c in controls_of(r, issue):
        t, now = latest(r, c.id, aspect), design(r, c) if aspect == "design" else operation(r, c)
        if t is None or t.id <= fix.tests_then:
            out.append(f"the {aspect} of '{c.name}' has not been tested since it was put right")
        elif aspect == "operation" and t.period_end < fix.day:
            out.append(f"the test of '{c.name}' is about the time before it was put right")
        elif not now.good:
            out.append(f"the {aspect} of '{c.name}' is still not shown to be good")
    return out


# --- what does not fit ------------------------------------------------------


def control_questions(r: Register, book: ControlBook) -> list[Question]:
    found = [q for x in r.of("control") if x.status != "retired" for q in _about(r, x)]
    found += [q for x in r.of("issue") for q in _about_issue(r, book, x)]
    found += [q for x in r.of("exception") for q in _about_exception(r, x)]
    order = ("contradiction", "overdue", "missing")
    return sorted(found, key=lambda q: (order.index(q.nature), q.record, q.rule, q.what))


def _names(r: Register, ids: list[str]) -> str:
    return " or ".join(r.records[i].name for i in ids) or "Nobody is left who can"


def _about(r: Register, x: Record) -> Iterator[Question]:
    plan, works = design(r, x), operation(r, x)
    for aspect in ("design", "operation"):
        if t := waiting(r, x.id, aspect):
            yield Question(
                "test-waiting",
                "missing",
                x.id,
                f"{r.records[t.person].name} tested the {aspect} on {t.day}, and nobody has confirmed it.",
                "One person's test does not count until somebody else has looked at it.",
                f"{_names(r, deciders_of(r, t))}: confirm or reject it.",
            )
        t = latest(r, x.id, aspect)
        if t and deficient(r, t) and not any(i.status != "closed" for i in issues_of(r, x.id)):
            yield Question(
                "deficiency-without-issue",
                "contradiction",
                x.id,
                f"The test of the {aspect} on {t.day} found something wrong, and no open issue speaks of it.",
                "Nobody is asked to put it right.",
                "Raise an issue from the test, with an owner and a date.",
            )
    if works.code == "failed":
        yield Question(
            "control-failed",
            "contradiction",
            x.id,
            " ".join(works.why),
            "It was shown not to work, so no risk is lowered by it.",
            works.next,
            latest(r, x.id, "operation").evidence,
        )
    elif not works.good and works.code not in ("not-in-use", "partly"):
        yield Question(
            "operation-not-shown",
            "missing",
            x.id,
            f"{OPERATION[works.code].capitalize()}. {' '.join(works.why)}",
            "It can be called neither working nor failed, so no risk is lowered by it.",
            works.next,
        )
    if not plan.good and waiting(r, x.id, "design") is None:
        nature = {"inadequate": "contradiction", "outdated": "overdue"}.get(plan.code, "missing")
        yield Question(
            "design-not-shown",
            nature,
            x.id,
            " ".join(plan.why),
            "Even a control that is done every time helps nobody if it is the wrong one.",
            plan.next,
        )
    for e in r.linked(x.id, "shows", back=True):
        state, due = e.state(r.today), e["due"]
        if due and due < r.today and state in ("requested", "incomplete", "rejected"):
            yield Question(
                "evidence-late",
                "overdue",
                x.id,
                f"'{e.name}' was wanted by {due} and is {state}.",
                "Until it is there, nobody can say whether the control works.",
                " ".join(_steps(r, [e])),
                (e.id,),
            )


def _about_issue(r: Register, book: ControlBook, x: Record) -> Iterator[Question]:
    if x.status == "awaiting-validation" and controls_of(r, x.id):
        missing = issue_obstacles(r, book, x.id)
        yield Question(
            "repair-not-shown",
            "missing",
            x.id,
            f"It is said to be put right since {book.fix(x.id).day}"
            + (f", but {'; '.join(missing)}." if missing else ", and a later test shows it."),
            "Saying so is not the same as showing it.",
            f"Test the {aspect_of(r, x.id)} again." if missing else f"{_names(r, issue_closers(r, book, x.id))}: close it.",
            tuple(c.id for c in controls_of(r, x.id)),
        )


def _about_exception(r: Register, x: Record) -> Iterator[Question]:
    helpers = r.linked(x.id, "compensated-by")
    if x.state(r.today) == "approved" and helpers and not any("effective" in possible(r, c) for c in helpers):
        yield Question(
            "compensation-not-shown",
            "contradiction",
            x.id,
            f"It was approved because {' and '.join(f'{c.name!r}' for c in helpers)} should help meanwhile. "
            f"Nothing shows that this works.",
            "While the exception lasts, the exposure is as big as without any help.",
            "Show that the compensating control works, or end the exception.",
            tuple(c.id for c in helpers),
        )
