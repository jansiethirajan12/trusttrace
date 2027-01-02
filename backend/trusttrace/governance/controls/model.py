"""The records of control assurance. Nothing here reads a database.

Two questions are kept apart everywhere. Design: would this control help, if it were done as described? Operation: was it
really done like that during a period? A good answer to one of them says nothing about the other.

All numbers belong to a fictional bank. They are examples, not a standard.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

ASPECTS = ("design", "operation")
DESIGN_QUESTIONS = {
    "cause": "Does it act on the cause or the effect of the risk?",
    "person": "Is it clear who performs it?",
    "often": "Is it done often enough to be in time?",
    "reaction": "Is it clear what happens when it finds something wrong?",
    "trace": "Does it leave a record that somebody else can check?",
}
ANSWERS = ("yes", "no", "unknown")
WAYS = {
    "inspection": "looked at records",
    "observation": "watched somebody do it",
    "repetition": "did it again and compared",
    "inquiry": "asked people",  # alone, this never shows that a control works
}
# How many cases have to be looked at, by how often the control is done. All of them, if there are fewer
SAMPLE = {"yearly": 1, "quarterly": 2, "monthly": 3, "weekly": 5, "daily": 20, "per-event": 25, "continuous": 25}
TOLERATED = 0.05  # up to this share of failed cases it "works with gaps". Above it, it failed
COUNTS_FOR = {"design": 730, "operation": 365}  # days. Afterwards it has to be tested again


@dataclass(frozen=True)
class ControlTest:
    """What one person found out about one of the two questions. It holds answers and numbers, never a conclusion."""

    id: int
    control: str
    aspect: str
    way: str
    procedure: str  # what exactly was done
    finding: str
    answers: dict  # design: question -> {"answer", "reason"}
    described: dict  # the control as it was described on that day
    period_start: date | None
    period_end: date | None
    population: int | None  # operation: how many cases there were
    passed: int | None
    failed: int | None
    unknown: int | None  # looked at, but nothing shows what happened. That is not a failure
    needed: int | None  # how many cases had to be looked at, by the rule of that day
    evidence: tuple[str, ...]
    person: str
    day: date
    issue: str | None = None  # what was raised because of it
    decided_by: str | None = None
    confirmed: bool | None = None  # empty: nobody has checked it yet
    decision_reason: str | None = None
    decided_on: date | None = None

    @property
    def sample(self) -> int:
        return (self.passed or 0) + (self.failed or 0) + (self.unknown or 0)


@dataclass(frozen=True)
class Submission:
    """One version of a piece of evidence that somebody handed in. Never changed: a better one is another submission."""

    id: int
    evidence: str
    content: str  # what it contains, and what is missing
    reference: str | None  # where the original is
    file_name: str | None
    file_size: int | None
    sha256: str | None
    person: str
    day: date
    decided_by: str | None = None
    outcome: str | None = None  # accepted, incomplete, rejected
    remark: str | None = None
    decided_on: date | None = None


@dataclass(frozen=True)
class Fix:
    """Somebody says that a deficiency was put right. Only a later test can show it."""

    id: int
    issue: str
    what: str
    person: str
    day: date
    tests_then: int  # the newest test at that moment. Only a later one counts


@dataclass(frozen=True)
class ControlBook:
    submissions: tuple[Submission, ...] = ()
    fixes: tuple[Fix, ...] = ()

    def latest(self, evidence: str) -> Submission | None:
        return next((s for s in reversed(self.submissions) if s.evidence == evidence), None)

    def fix(self, issue: str) -> Fix | None:
        return next((f for f in reversed(self.fixes) if f.issue == issue), None)


@dataclass(frozen=True)
class Conclusion:
    """What can be said today about one of the two questions, and why. Always calculated, never stored."""

    code: str
    why: tuple[str, ...]
    next: str | None  # the next step. Empty: nothing to do
    test: int | None = None  # the test it rests on
    good: bool = field(default=False)


DESIGN = {
    "adequate": "designed well",
    "inadequate": "not designed well",
    "unclear": "not clear yet",
    "not-assessed": "not assessed",
    "outdated": "assessed too long ago, or changed since",
}
OPERATION = {
    "effective": "works as intended",
    "partly": "works with gaps",
    "failed": "was shown not to work",
    "missing": "nothing shows whether it works: evidence is missing",
    "incomplete": "not concluded: the evidence is incomplete",
    "too-few": "not concluded: not tested enough",
    "unverified": "not verified: no accepted evidence counts today",
    "not-in-use": "not in operation",
}
