"""Expected against observed: what was approved for an identity, what it holds, and what it really did."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from ..domain import Event, Perm, World
from .authority import Authority, approvals_for


@dataclass(frozen=True)
class Use:
    perm: Perm
    verdict: str  # as expected, not approved, never used, unapproved and unused
    times_used: int
    refused: int  # attempts that the target rejected
    last_used: datetime | None
    evidence: tuple[str, ...]  # the most recent uses


def compare_behaviour(world: World, identity: str, authority: Authority) -> list[Use]:
    """Approval is judged as it stands today. Drift judges every use by its own date, so the two can differ."""
    tried: dict[Perm, list[Event]] = defaultdict(list)
    for e in world.events:
        if e.actor == identity and e.type == "access":
            tried[Perm(e.target, e.action)].append(e)
    out = []
    for perm in sorted(set(authority.get(identity, {})) | set(tried)):
        worked = [e for e in tried[perm] if e.success]
        approved = approvals_for(world, identity, perm) is not None
        verdict = (("as expected" if approved else "not approved") if worked
                   else "never used" if approved else "unapproved and unused")
        out.append(Use(perm, verdict, len(worked), len(tried[perm]) - len(worked),
                       max((e.ts for e in worked), default=None), tuple(e.id for e in tried[perm][-5:])))
    order = ("not approved", "unapproved and unused", "as expected", "never used")
    return sorted(out, key=lambda u: (order.index(u.verdict), u.perm))
