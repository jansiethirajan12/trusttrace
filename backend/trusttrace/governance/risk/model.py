"""The records of risk assessment. Nothing here reads a database."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .method import Judged, Method

TREATMENTS = {
    "reduce": "do something that lowers it",
    "avoid": "stop what causes it",
    "transfer": "let somebody else carry the loss",
    "accept": "live with it for a limited time. It stays as big as it is",
}


@dataclass(frozen=True)
class Assessment:
    """Judgements of one person, and the rating calculated from them with one version of the method. Never changed later."""

    id: int
    risk: str
    method: int
    category: str  # as it was then, because the limit depends on it
    scenario: str
    likelihood: int
    likelihood_reason: str
    impacts: dict[str, int]
    impact_reason: str
    controls: tuple[Judged, ...]
    inherent: str
    residual: str
    likelihood_after: int  # with what the controls are shown to do
    impact_after: int
    why: tuple[str, ...]
    person: str
    day: date
    decided_by: str | None = None
    confirmed: bool | None = None  # empty: nobody has checked it yet
    decision_reason: str | None = None
    decided_on: date | None = None


@dataclass(frozen=True)
class Action:
    id: int
    treatment: int
    what: str
    owner: str
    due: date
    done_on: date | None = None
    done_by: str | None = None
    rated_then: int | None = None  # the newest assessment when it was done. Only a later one can show what it changed
    note: str | None = None
    evidence: str | None = None


@dataclass(frozen=True)
class Treatment:
    id: int
    risk: str
    assessment: int  # the rating that the decision rests on
    rating: str
    kind: str
    plan: str
    until: date | None  # the last day of an acceptance
    proposed_by: str
    proposed_on: date
    decided_by: str | None = None
    agreed: bool | None = None
    decision_reason: str | None = None
    decided_on: date | None = None
    ended_on: date | None = None
    ended_because: str | None = None
    actions: tuple[Action, ...] = ()

    @property
    def open(self) -> bool:
        return self.ended_on is None and self.agreed is not False

    def accepts(self, day: date) -> bool:
        return self.kind == "accept" and self.agreed is True and self.ended_on is None and day <= self.until


@dataclass(frozen=True)
class RiskBook:
    """All methods, assessments and treatments of one organisation, read at one moment. Oldest first."""

    methods: dict[int, Method] = field(default_factory=dict)
    about: dict[int, dict] = field(default_factory=dict)  # who made which version, when and why
    assessments: tuple[Assessment, ...] = ()
    treatments: tuple[Treatment, ...] = ()

    @property
    def method(self) -> Method | None:
        return self.methods[max(self.methods)] if self.methods else None

    def confirmed(self, risk: str) -> list[Assessment]:
        """Oldest first. The last one counts. Only one can wait at a time, so this is also the order of confirming."""
        return [a for a in self.assessments if a.risk == risk and a.confirmed]

    def current(self, risk: str) -> Assessment | None:
        return next(reversed(self.confirmed(risk)), None)

    def done_since(self, risk: str) -> list[Action]:
        """Finished work that the rating which counts does not know yet."""
        now = self.current(risk)
        finished = [x for t in self.treatments if t.risk == risk for x in t.actions if x.done_on]
        return [x for x in finished if now is None or now.id <= (x.rated_then or 0)]

    def waiting(self, risk: str) -> Assessment | None:
        return next((a for a in self.assessments if a.risk == risk and a.confirmed is None), None)

    def treatment(self, risk: str) -> Treatment | None:
        """The one that was agreed and applies. Only one at a time."""
        return next((t for t in self.treatments if t.risk == risk and t.open and t.agreed), None)

    def proposal(self, risk: str) -> Treatment | None:
        """The one that waits for a decision. What was agreed before applies until then."""
        return next((t for t in self.treatments if t.risk == risk and t.open and t.agreed is None), None)
