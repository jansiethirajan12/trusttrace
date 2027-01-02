"""The vocabulary of access. Nothing here reads a database.

The bank's rules are in `Policy`. They are examples for a fictional bank, not a standard.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

BASES = ("standing", "temporary", "emergency")
REQUEST_STATES = ("open", "approved", "rejected", "withdrawn")
STEPS = {"owner": "the owner of the role or application", "security": "a second person from security or risk"}


@dataclass(frozen=True)
class Policy:
    """Every limit in one place, so that it can be read, questioned and changed."""

    review_days: int = 365  # how long a confirmation of ordinary access counts
    privileged_review_days: int = 90
    dormant_days: int = 90
    longest_temporary: int = 90
    emergency_days: int = 1
    emergency_review_days: int = 3
    second_line: tuple[str, ...] = ("Information Security", "Technology Risk")  # departments that give the second approval


POLICY = Policy()


@dataclass(frozen=True)
class Permission:
    id: str  # app:payments-hub#release-payment
    app: str
    label: str
    privileged: bool = False  # far-reaching: it can bypass the normal way of working
    duty: str | None = None  # one half of something that no single person may do alone


@dataclass(frozen=True)
class Role:
    """What a job needs. `included` comes with the role; `eligible` may be asked for, but only for a limited time."""

    id: str
    name: str
    purpose: str
    department: str | None  # only for people of this department; empty means every department
    types: tuple[str, ...]  # which types of identity may hold it
    owner: str
    included: frozenset[str] = frozenset()
    eligible: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Conflict:
    """Two duties that must not be in one hand."""

    id: str
    name: str
    first: str
    second: str
    why: str


@dataclass(frozen=True)
class Access:
    """One identity holds one role or one single permission for a time."""

    id: int
    identity: str
    role: str | None
    permission: str | None
    basis: str
    since: date
    until: date | None = None  # the first day on which it no longer applies
    reason: str = ""
    request: int | None = None
    approved_by: str | None = None
    last_used: date | None = None

    def on(self, day: date) -> bool:
        return self.since <= day and (self.until is None or day < self.until)


@dataclass(frozen=True)
class Passed:
    """A permission that one identity lets another one use, for example a person an AI agent."""

    id: int
    giver: str
    receiver: str
    permission: str
    since: date
    until: date | None = None
    reason: str = ""

    def on(self, day: date) -> bool:
        return self.since <= day and (self.until is None or day < self.until)


@dataclass(frozen=True)
class Decision:
    step: str
    person: str
    approve: bool
    reason: str
    day: date


@dataclass(frozen=True)
class AccessRequest:
    id: int
    identity: str
    role: str | None
    permission: str | None
    basis: str
    until: date | None
    requested_by: str
    reason: str
    status: str
    made_on: date
    decisions: tuple[Decision, ...] = ()


@dataclass(frozen=True)
class ReviewItem:
    id: int
    access: int
    identity: str
    person: str | None = None
    keep: bool | None = None
    reason: str | None = None
    day: date | None = None


@dataclass(frozen=True)
class Review:
    """A round in which every listed access is confirmed or removed."""

    id: int
    name: str
    scope: str  # privileged or all
    due: date
    opened_on: date
    closed_on: date | None = None
    items: tuple[ReviewItem, ...] = ()


@dataclass(frozen=True)
class Book:
    """All access of one organisation, past and present, read at one moment."""

    permissions: dict[str, Permission] = field(default_factory=dict)
    roles: dict[str, Role] = field(default_factory=dict)
    conflicts: tuple[Conflict, ...] = ()
    access: tuple[Access, ...] = ()
    passed: tuple[Passed, ...] = ()
    requests: tuple[AccessRequest, ...] = ()
    reviews: tuple[Review, ...] = ()
    policy: Policy = POLICY

    def held(self, identity: str, day: date) -> list[Access]:
        return [a for a in self.access if a.identity == identity and a.on(day)]

    def gives(self, a: Access | AccessRequest) -> frozenset[str]:
        """The permissions that come with it."""
        return self.roles[a.role].included if a.role else frozenset({a.permission})

    def label(self, a: Access | AccessRequest) -> str:
        return self.roles[a.role].name if a.role else self.permissions[a.permission].label

    def privileged(self, permissions) -> frozenset[str]:
        return frozenset(p for p in permissions if self.permissions[p].privileged)

    def confirmed(self, a: Access) -> ReviewItem | None:
        """The last time somebody looked at it and decided to keep it."""
        found = [i for r in self.reviews for i in r.items if i.access == a.id and i.keep]
        return max(found, key=lambda i: (i.day, i.id), default=None)

    def review_due(self, a: Access) -> date:
        """Somebody agreed when it was given. That counts for a while, and then somebody has to look again."""
        last = self.confirmed(a)
        days = self.policy.privileged_review_days if self.privileged(self.gives(a)) else self.policy.review_days
        return (last.day if last else a.since) + timedelta(days=days)
