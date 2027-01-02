"""The vocabulary of application governance. Nothing here reads a database.

Steps, areas and limits are examples for a fictional bank. They are not a standard and not taken from a real one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

AREAS = {
    "business": "Is it clear what the bank loses if it stops, and who decides about it?",
    "data": "Is its data protected as its class demands?",
    "access": "Does everybody and everything have only the access that is needed?",
    "security": "Is its technology supported, and are known weaknesses repaired?",
    "recovery": "Was it tried to bring it back within the time that is allowed?",
    "suppliers": "Is it clear what happens if a supplier, or another application it needs, fails?",
}
ANSWERS = {"fine": "looked at, nothing to solve", "concern": "looked at, something is wrong", "unknown": "nobody knows yet"}

# What an assessment rests on, and which areas have to be looked at again if it changes
FACTS = {
    "criticality": ("business", "recovery"),
    "data_class": ("data", "access", "security"),
    "hosting": ("data", "security", "recovery", "suppliers"),
    "technology": ("security", "recovery"),
    "needs": ("recovery", "suppliers"),
    "providers": ("data", "recovery", "suppliers"),
}
LOCKED = ("criticality", "data_class", "hosting", "technology")  # after the approval these change only by an agreed request
FREE = ("proposed", "under-assessment")  # nothing was approved yet, so a mistake can simply be corrected

ASSESSMENT_DAYS = 365
ENDS_SOON = 180  # days before the support of a technology ends
PRIVILEGED_LIMIT = 2  # how many may hold far-reaching permissions in one application before somebody asks why


@dataclass(frozen=True)
class Move:
    """One step of the lifecycle. `agreed`: somebody else has to agree. `gates`: what must be in order."""

    says: str
    agreed: bool = False
    gates: tuple[str, ...] = ()


APPROVAL = ("owners", "assessed", "concerns")
GO_LIVE = (*APPROVAL, "technology", "controls", "risks", "issues", "needed")
MOVES: dict[tuple[str, str], Move] = {
    ("proposed", "under-assessment"): Move("Start the assessment", gates=("asked",)),
    ("under-assessment", "proposed"): Move("Send it back"),
    ("under-assessment", "approved"): Move("Approve it", True, APPROVAL),
    ("approved", "in-development"): Move("Start to build it"),
    ("approved", "testing"): Move("Start to test it, because it was bought"),
    ("in-development", "testing"): Move("Start to test it"),
    ("testing", "in-development"): Move("Go back to building"),
    ("testing", "production"): Move("Go live", True, GO_LIVE),
    ("production", "under-review"): Move("Review it"),
    ("under-review", "production"): Move("Keep it in production", True, GO_LIVE),
    ("production", "retiring"): Move("Plan its end", True, ("day",)),
    ("under-review", "retiring"): Move("Plan its end", True, ("day",)),
    ("retiring", "production"): Move("Keep it after all", True, GO_LIVE),
    ("retiring", "retired"): Move("Switch it off", True, ("unused",)),
    ("proposed", "retired"): Move("Give it up", True, ("unused",)),
    ("under-assessment", "retired"): Move("Give it up", True, ("unused",)),
    ("approved", "retired"): Move("Give it up", True, ("unused",)),
}

CHANGES = {
    "criticality": "How important it is",
    "data_class": "Its most sensitive data",
    "hosting": "Where it runs",
    "technology": "What it is built with",
    "add-provider": "A supplier is added",
    "end-provider": "A supplier is no longer used",
    "add-need": "It will need another application",
    "end-need": "It no longer needs another application",
    "switch-off": "It is switched off",
}
KINDS_OF_REQUEST = ("move", "change", "transfer")
LINE = "line-manager"  # the 'role' of a request for another line manager


@dataclass(frozen=True)
class AppAssessment:
    """One person's answers about six areas, and the facts they rested on. Never changed later."""

    id: int
    app: str
    answers: dict[str, dict]  # area: {"answer", "reason"}
    facts: dict
    person: str
    day: date
    decided_by: str | None = None
    confirmed: bool | None = None
    decision_reason: str | None = None
    decided_on: date | None = None


@dataclass(frozen=True)
class Agreement:
    person: str
    agree: bool
    reason: str
    day: date


@dataclass(frozen=True)
class GovRequest:
    """Something that has no effect until everybody who is needed has agreed. Then it is carried out at once."""

    id: int
    record: str
    kind: str
    topic: str  # the new status, the kind of change, or the role that gets a new holder
    value: str | None
    before: str | None  # as it was when somebody asked. If it is different later, the request no longer fits
    person: str
    day: date
    reason: str
    status: str  # open, done, refused, withdrawn
    closed_on: date | None = None
    affected: tuple[str, ...] = ()  # risks and controls that have to be looked at again, once it is done
    rated_then: int | None = None  # the newest risk assessment when it was carried out. Only a later one knows about it
    tested_then: int | None = None  # the same for tests of controls
    agreements: tuple[Agreement, ...] = ()


@dataclass(frozen=True)
class AppBook:
    """All assessments and requests of one organisation, read at one moment. Oldest first."""

    assessments: tuple[AppAssessment, ...] = ()
    requests: tuple[GovRequest, ...] = ()

    def current(self, app: str) -> AppAssessment | None:
        """The newest confirmed one."""
        return next((a for a in reversed(self.assessments) if a.app == app and a.confirmed), None)

    def waiting(self, app: str) -> AppAssessment | None:
        return next((a for a in self.assessments if a.app == app and a.confirmed is None), None)

    def open(self, record: str) -> list[GovRequest]:
        return [q for q in self.requests if q.record == record and q.status == "open"]
