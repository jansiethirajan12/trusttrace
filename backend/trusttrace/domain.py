"""The vocabulary of TrustTrace. Every engine speaks in these types and nothing else.

All records are frozen (read-only). A simulation therefore has to build a modified copy
of the World; it cannot damage the original by accident.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import NamedTuple

IDENTITY_TYPES = frozenset({"human", "ai_agent", "sub_agent", "service_account", "cloud_workload", "unknown"})


class Perm(NamedTuple):
    """The right to perform one action on one resource, e.g. app:payments-core#admin."""

    resource: str
    action: str

    def __str__(self) -> str:
        return f"{self.resource}#{self.action}"


def _active(start: datetime, end: datetime | None, at: datetime) -> bool:
    return start <= at and (end is None or at < end)


@dataclass(frozen=True)
class Node:
    id: str
    type: str
    name: str
    created_at: datetime
    owner: str | None = None
    purpose: str = ""
    status: str = "active"
    registered: bool = True
    criticality: int = 1  # 1 (low) to 5 (critical)
    data_class: str | None = None  # internal, confidential, restricted
    monitored: float = 1.0  # share of its activity that is monitored, 0 to 1
    runs_as: str | None = None  # application -> the account it runs as
    vendor: str | None = None  # integration account -> its vendor
    retired_at: datetime | None = None  # when it was decommissioned

    @property
    def is_identity(self) -> bool:
        return self.type in IDENTITY_TYPES


@dataclass(frozen=True)
class Approval:
    id: str
    subject: str
    approver: str
    scope: frozenset[Perm]
    granted_at: datetime
    expires_at: datetime | None = None

    @property
    def counts(self) -> bool:
        """Nobody can approve their own power."""
        return self.approver != self.subject


@dataclass(frozen=True)
class Grant:
    """A permission given directly to an identity."""

    id: str
    principal: str
    perm: Perm
    granted_at: datetime
    ended_at: datetime | None = None
    basis: str = "declared"  # "observed" = seen being used in logs, but no grant is on record

    def active(self, at: datetime) -> bool:
        return _active(self.granted_at, self.ended_at, at)


@dataclass(frozen=True)
class Delegation:
    """Authority passed from parent to child."""

    id: str
    parent: str
    child: str
    mode: str  # passthrough or scoped
    created_at: datetime
    scope: frozenset[Perm] = frozenset()
    ended_at: datetime | None = None
    status: str = "declared"  # declared or observed
    evidence: tuple[str, ...] = ()
    beyond_parent: frozenset[Perm] = frozenset()  # scope the parent never held itself

    def active(self, at: datetime) -> bool:
        return _active(self.created_at, self.ended_at, at)


@dataclass(frozen=True)
class Credential:
    id: str
    subject: str
    created_at: datetime
    expires_at: datetime | None = None
    stored_in: str | None = None  # application holding this secret


@dataclass(frozen=True)
class AgentInstance:
    """One running copy of an agent. The agent is the lasting identity; its copies start and stop, and share its power."""

    id: str
    agent: str
    started_at: datetime
    ended_at: datetime | None = None
    host: str = ""

    def active(self, at: datetime) -> bool:
        return _active(self.started_at, self.ended_at, at)


@dataclass(frozen=True)
class Dependency:
    """source needs target in order to work."""

    source: str
    target: str
    since: datetime

    @property
    def id(self) -> str:
        return f"dep:{self.source}>{self.target}"


@dataclass(frozen=True)
class Event:
    id: str
    ts: datetime
    source: str  # which log it came from
    type: str  # access, agent.invoked, token.minted, owner.changed
    actor: str
    target: str
    action: str = ""
    credential: str | None = None
    trace: str | None = None
    success: bool = True
    scope: frozenset[Perm] = frozenset()
    instance: str | None = None  # the running copy of the agent that did it
    old_value: str | None = None  # owner.changed: who owned it before


@dataclass(frozen=True)
class Step:
    principal: str
    perm: Perm


@dataclass(frozen=True)
class Workflow:
    """Legitimate business work. Used to work out what an intervention would break."""

    id: str
    name: str
    service: str
    steps: tuple[Step, ...]
    documented: bool = True


@dataclass(frozen=True)
class Change:
    """What a project wants to add or remove. Only a plan: nothing in here exists yet."""

    nodes: tuple[Node, ...] = ()
    grants: tuple[Grant, ...] = ()
    delegations: tuple[Delegation, ...] = ()
    credentials: tuple[Credential, ...] = ()
    approvals: tuple[Approval, ...] = ()
    dependencies: tuple[Dependency, ...] = ()
    workflows: tuple[Workflow, ...] = ()  # the work the project is meant to make possible
    removes: frozenset[str] = frozenset()  # ids of existing grants, delegations or credentials


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    kind: str  # application, integration, ai-agent, cloud-migration, permission-change
    owner: str
    summary: str
    go_live: datetime
    change: Change
    evidence: frozenset[tuple[str, str]] = frozenset()  # (kind of document, what it is about)


@dataclass(frozen=True)
class World:
    """Everything known about the organisation: declared records plus observed events."""

    now: datetime
    nodes: dict[str, Node]
    grants: tuple[Grant, ...]
    delegations: tuple[Delegation, ...]
    credentials: tuple[Credential, ...]
    approvals: tuple[Approval, ...]
    dependencies: tuple[Dependency, ...]
    workflows: tuple[Workflow, ...]
    events: tuple[Event, ...]
    projects: tuple[Project, ...] = ()  # planned changes, not part of the company yet
    instances: tuple[AgentInstance, ...] = ()  # the inventory of running agents
    # The next three are only ever filled in by an intervention:
    denied: frozenset[tuple[str, Perm]] = frozenset()
    gated: frozenset[tuple[str, Perm]] = frozenset()
    disabled: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Scenario:
    """One planted problem, and the detection rule that should report it."""

    rule: str
    subject: str
    story: str


@dataclass(frozen=True)
class GroundTruth:
    """The answer key. Only tests and experiments may import this; engines never see it."""

    unregistered: frozenset[str]
    hidden_links: frozenset[tuple[str, str]]
    inflated: frozenset[str]
    lineage: dict[tuple[str, Perm], tuple[str, ...]] = field(default_factory=dict)
    drift_onset: dict[str, datetime] = field(default_factory=dict)  # when each identity left its approved state
    project_verdict: dict[str, str] = field(default_factory=dict)  # ready, evidence needed, not ready
    project_problems: dict[str, frozenset[str]] = field(default_factory=dict)  # security gates that must fail
    scenarios: tuple[Scenario, ...] = ()  # every planted problem, by name

    def expected(self, rule: str) -> frozenset[str]:
        return frozenset(s.subject for s in self.scenarios if s.rule == rule)
