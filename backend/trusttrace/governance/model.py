"""The vocabulary of governance: ten kinds of record, how they may be connected, and who can be responsible for them.

Tables, input checks, API and website all read this one description, so they cannot disagree.
Scales and lists are examples for a fictional bank. They are not taken from a real one, and are not a standard.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .applications.model import GovRequest
    from .controls.model import ControlTest

LEVELS = ("low", "medium", "high", "critical")
RECOVERY = ("4-hours", "1-day", "3-days", "1-week")
PEOPLE = frozenset({"employee", "contractor", "third-party"})
ACCOUNTABLE = frozenset({"employee", "contractor"})  # somebody from outside cannot answer for the bank's decisions


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    type: str = "text"  # text, choice, date, flag, person
    options: tuple[str, ...] = ()
    required: bool = True
    decided: bool = False  # the result of a decision. Nobody may simply type it in


@dataclass(frozen=True)
class Kind:
    name: str
    label: str
    plural: str
    meaning: str
    prefixes: tuple[str, ...]
    statuses: tuple[str, ...]  # the first one is where a new record starts
    fields: tuple[Field, ...]
    owners: tuple[str, ...]  # the roles that have to be filled


CATEGORIES = (
    "identity-and-access",
    "application-security",
    "infrastructure",
    "data-protection",
    "third-party",
    "cloud",
    "ai-and-automation",
    "change-and-project",
    "operational-resilience",
    "technology-dependency",
    "privileged-access",
    "control-effectiveness",
)
IDENTITY_PREFIX = {
    "employee": "human",
    "contractor": "human",
    "third-party": "human",
    "service-account": "svc",
    "application": "svc",
    "api": "svc",
    "machine": "wl",
    "ai-agent": "agent",
}

KINDS: dict[str, Kind] = {
    k.name: k
    for k in (
        Kind(
            "identity",
            "Identity",
            "Identities",
            "A person, account, machine or AI agent that can act.",
            ("human", "svc", "wl", "agent"),
            ("active", "suspended", "left", "retired"),
            (
                Field("type", "Type", "choice", tuple(IDENTITY_PREFIX)),
                Field("department", "Department", required=False),
                Field("purpose", "What it is for"),
                Field("privileged", "Has far-reaching rights", "flag"),
            ),
            ("accountable",),
        ),
        Kind(
            "application",
            "Application",
            "Applications",
            "A system the bank uses or builds.",
            ("app",),
            (
                "proposed",
                "under-assessment",
                "approved",
                "in-development",
                "testing",
                "production",
                "under-review",
                "retiring",
                "retired",
            ),
            (
                Field("purpose", "Business purpose"),
                Field("criticality", "Criticality", "choice", LEVELS),
                Field("data_class", "Most sensitive data", "choice", ("public", "internal", "confidential", "restricted")),
                Field(
                    "hosting", "Where it runs", "choice", ("own-data-centre", "private-cloud", "public-cloud", "vendor-hosted")
                ),
                Field("technology", "Built with", required=False),
                Field("supported_until", "Technology is supported until", "date", required=False),
                Field("recovery", "Must work again within", "choice", RECOVERY, required=False),
                Field("retire_on", "Is to be switched off on", "date", required=False),
            ),
            ("business", "application", "technical"),
        ),
        Kind(
            "service",
            "Business service",
            "Business services",
            "Something customers or the bank rely on. Systems exist to support it.",
            ("service",),
            ("active", "retired"),
            (Field("description", "What it does"), Field("criticality", "Criticality", "choice", LEVELS)),
            ("business",),
        ),
        Kind(
            "third-party",
            "Third party",
            "Third parties",
            "Another company that the bank depends on.",
            ("vendor",),
            ("proposed", "active", "ended"),
            (Field("service", "What it delivers"), Field("criticality", "Criticality", "choice", LEVELS)),
            ("relationship",),
        ),
        Kind(
            "project",
            "Project",
            "Projects",
            "A planned change, until it is live and reviewed.",
            ("project",),
            (
                "initiation",
                "screening",
                "materiality",
                "risk-assessment",
                "application-impact",
                "access-impact",
                "security-assessment",
                "third-party-assessment",
                "control-impact",
                "approvals",
                "testing",
                "go-live",
                "review",
                "closed",
            ),
            (Field("summary", "What it changes"), Field("go_live", "Planned go-live", "date", required=False)),
            ("sponsor", "manager"),
        ),
        Kind(
            "risk",
            "Risk",
            "Risks",
            "Something that could happen. It has not happened yet.",
            ("risk",),
            ("identified", "assessed", "in-treatment", "accepted", "closed"),
            (
                Field("category", "Category", "choice", CATEGORIES),
                Field("cause", "Because of"),
                Field("event", "This could happen"),
                Field("impact", "Which would mean"),
                Field("source", "Noticed through", required=False),
                Field("accepted_until", "Accepted until", "date", required=False, decided=True),
            ),
            ("risk",),
        ),
        Kind(
            "control",
            "Control",
            "Controls",
            "Something done regularly to prevent a risk, notice it, or limit it.",
            ("control",),
            ("proposed", "in-operation", "retired"),
            (
                Field("objective", "What it should achieve"),
                Field("nature", "Nature", "choice", ("preventive", "detective", "corrective")),
                Field(
                    "frequency",
                    "How often",
                    "choice",
                    ("continuous", "daily", "weekly", "monthly", "quarterly", "yearly", "per-event"),
                ),
                Field("evidence_needed", "What would show that it works"),
                Field("category", "Category", "choice", CATEGORIES, required=False),
                Field("scope", "What it is done for", required=False),
                Field("testing", "How it is tested", required=False),
            ),
            ("control",),
        ),
        Kind(
            "evidence",
            "Evidence",
            "Evidence",
            "A document or record about a period that supports a statement.",
            ("evidence",),
            ("requested", "submitted", "incomplete", "under-review", "accepted", "rejected"),
            (
                Field("description", "What it shows"),
                Field("period_start", "Period from", "date", required=False),
                Field("period_end", "Period to", "date", required=False),
                Field("valid_until", "Counts until", "date", required=False, decided=True),
                Field("remark", "Result of the review", required=False, decided=True),
                Field("due", "Wanted by", "date", required=False),
            ),
            ("evidence",),
        ),
        Kind(
            "issue",
            "Issue",
            "Issues",
            "Something that is wrong now and has to be put right.",
            ("issue",),
            ("open", "in-remediation", "awaiting-validation", "closed"),
            (
                Field("description", "What is wrong"),
                Field("severity", "Severity", "choice", LEVELS),
                Field("cause", "Root cause", required=False),
                Field("due", "To be solved by", "date", required=False),
            ),
            ("issue",),
        ),
        Kind(
            "exception",
            "Exception",
            "Exceptions",
            "A permitted, temporary departure from a rule. The exposure stays.",
            ("exception",),
            ("requested", "approved", "rejected", "closed"),
            (
                Field("justification", "Why it is needed"),
                Field("expires", "Ends after", "date"),
                Field("requested_by", "Requested by", "person"),
                Field("approved_by", "Approved by", "person", required=False, decided=True),
            ),
            ("risk",),
        ),
    )
}


@dataclass(frozen=True)
class Relation:
    """A connection `source relation target`, such as: application supports service.

    `forward` says which way trouble travels. If an application fails, the service it supports is affected: forward.
    If application A needs B, trouble in B reaches A: against the direction of the sentence, so not forward.
    """

    name: str
    source: str
    target: str
    says: str
    forward: bool = True
    carries: bool = True  # false: says something about people, and no trouble travels along it


RELATIONS: tuple[Relation, ...] = (
    Relation("uses", "identity", "application", "can use"),
    Relation("runs-as", "application", "identity", "runs as", False),
    Relation("reports-to", "identity", "identity", "reports to", False, False),
    Relation("works-for", "identity", "third-party", "belongs to", False),
    Relation("supports", "application", "service", "supports"),
    Relation("needs", "application", "application", "needs", False),
    Relation("provides", "third-party", "application", "provides or connects to"),
    Relation("changes", "project", "application", "introduces or changes"),
    Relation("introduces", "project", "identity", "introduces"),
    Relation("involves", "project", "third-party", "relies on", False),
    Relation("affects", "risk", "application", "would affect"),
    Relation("affects", "risk", "identity", "would involve"),
    Relation("affects", "risk", "service", "would affect"),
    Relation("affects", "risk", "third-party", "would involve"),
    Relation("affects", "risk", "project", "would affect"),
    Relation("mitigates", "control", "risk", "is meant to reduce"),
    Relation("covers", "control", "application", "is performed on"),
    Relation("shows", "evidence", "control", "is about"),
    Relation("concerns", "issue", "control", "is a deficiency of"),
    Relation("concerns", "issue", "application", "concerns"),
    Relation("concerns", "issue", "risk", "increases"),
    Relation("departs-from", "exception", "control", "departs from"),
    Relation("applies-to", "exception", "application", "applies to"),
    Relation("leaves-open", "exception", "risk", "leaves open"),
    Relation("compensated-by", "exception", "control", "is compensated by", False),
)
RELATION = {(r.name, r.source, r.target): r for r in RELATIONS}
BASES = ("declared", "observed", "inferred")


@dataclass(frozen=True)
class Organisation:
    id: str
    name: str
    about: str
    frozen_on: date | None = None  # a demo organisation can live on one fixed day, so that its story stays true

    def today(self) -> date:
        return self.frozen_on or date.today()


@dataclass(frozen=True)
class Record:
    id: str
    kind: str
    name: str
    status: str
    values: dict = field(default_factory=dict)
    version: int = 1

    def __getitem__(self, name: str):
        return self.values.get(name)

    def state(self, today: date) -> str:
        """The status as it counts today. 'expired' is never stored: a date passes without anybody pressing a button."""
        last = {"evidence": ("accepted", "valid_until", "expired"), "exception": ("approved", "expires", "expired"),
                "risk": ("accepted", "accepted_until", "acceptance-expired")}.get(self.kind)
        if last and self.status == last[0] and self[last[1]] and self[last[1]] < today:
            return last[2]
        return self.status


@dataclass(frozen=True)
class Link:
    id: int
    relation: str
    source: str
    target: str
    basis: str
    since: date
    until: date | None = None
    note: str = ""


@dataclass(frozen=True)
class Ownership:
    record: str
    role: str
    owner: str
    since: date
    until: date | None = None  # the first day on which it no longer applies
    reason: str = ""
    approved_by: str | None = None

    def on(self, day: date) -> bool:
        return self.since <= day and (self.until is None or day < self.until)


@dataclass(frozen=True)
class Register:
    """Everything on record about one organisation, read at one moment."""

    organisation: Organisation
    records: dict[str, Record]
    links: tuple[Link, ...]  # only those that apply now
    owners: tuple[Ownership, ...]  # past and present
    tests: tuple[ControlTest, ...] = ()  # of controls, oldest first
    changes: tuple[GovRequest, ...] = ()  # of applications, agreed and carried out, oldest first

    @property
    def today(self) -> date:
        return self.organisation.today()

    def of(self, kind: str) -> list[Record]:
        return [r for r in self.records.values() if r.kind == kind]

    def relation(self, link: Link) -> Relation:
        return RELATION[link.relation, self.records[link.source].kind, self.records[link.target].kind]

    def linked(self, id: str, relation: str, back: bool = False) -> list[Record]:
        """What `id` points at with this relation, or with `back` what points at `id`."""
        return [
            self.records[x.source if back else x.target]
            for x in self.links
            if x.relation == relation and (x.target if back else x.source) == id
        ]

    def owner(self, id: str, role: str, day: date | None = None) -> str | None:
        return next((o.owner for o in self.owners if o.record == id and o.role == role and o.on(day or self.today)), None)

    def roles(self, record: Record) -> tuple[str, ...]:
        """The roles somebody has to fill. A person answers for themselves."""
        if record.kind == "identity" and record["type"] in PEOPLE:
            return ()
        return KINDS[record.kind].owners


class Refused(ValueError):
    """The records do not allow this. The message is written for the person who tried."""


TEXT_LIMIT, NAME_LIMIT = 2000, 120
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,60}")


def checked_id(kind: str, id: str, values: dict) -> str:
    prefix, _, rest = id.partition(":")
    allowed = (IDENTITY_PREFIX.get(values.get("type"), "?"),) if kind == "identity" else KINDS[kind].prefixes
    if prefix not in allowed or not SLUG.fullmatch(rest):
        raise Refused(f"the id must look like {allowed[0]}:short-name, with a-z, 0-9 and dashes")
    return id


def checked_values(kind: str, sent: dict, *, partly: bool = False, decisions: bool = False) -> dict:
    """Turns what was sent into clean values, or explains what is wrong. `partly`: only some fields are being changed.

    `decisions` is for code that carries out a decision. Without it, a decided field such as 'approved by' is refused.
    """
    known = {f.name: f for f in KINDS[kind].fields}
    if unknown := sorted(set(sent) - set(known)):
        raise Refused(f"{KINDS[kind].label.lower()} has no field {unknown[0]}")
    out = {}
    for name, f in known.items():
        if name not in sent:
            if f.required and not partly:
                raise Refused(f"'{f.label}' is needed")
            continue
        if f.decided and not decisions:
            raise Refused(f"'{f.label}' is the result of a decision and cannot be typed in")
        out[name] = _checked(f, sent[name])
    return out


def _checked(f: Field, value: object) -> object:
    if value is None or value == "":
        if f.required:
            raise Refused(f"'{f.label}' is needed")
        return None
    if f.type == "flag":
        if not isinstance(value, bool):
            raise Refused(f"'{f.label}' must be true or false")
        return value
    if f.type == "date":
        if type(value) is date:
            return value
        try:
            return date.fromisoformat(value)
        except (TypeError, ValueError):
            raise Refused(f"'{f.label}' must be a date such as 2027-03-01") from None
    if not isinstance(value, str) or len(value) > TEXT_LIMIT:
        raise Refused(f"'{f.label}' must be text of at most {TEXT_LIMIT} characters")
    value = value.strip()
    if f.type == "choice" and value not in f.options:
        raise Refused(f"'{f.label}' must be one of: {', '.join(f.options)}")
    if not value and f.required:
        raise Refused(f"'{f.label}' is needed")
    return value or None


def check_dates(kind: str, values: dict) -> None:
    """Dates that contradict each other."""
    start, end, valid = (values.get(n) for n in ("period_start", "period_end", "valid_until"))
    if kind == "evidence" and start and end and end < start:
        raise Refused("the period ends before it starts")
    if kind == "evidence" and end and valid and valid < end:
        raise Refused("evidence cannot stop counting before its own period ends")
