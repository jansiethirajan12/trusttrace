"""ATTENUATE: does each delegation hand on no more than it should?

Three amounts are compared for every delegation, because they answer different questions:
  available   what the parent itself had to give
  received    what the child gets through this delegation
  approved    what somebody approved for the child
Receiving more than was available is an EXPANSION: power appeared from nowhere. Receiving more than was approved, but no
more than was available, is EXCESSIVE: real power, passed on without permission.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ..domain import Delegation, Perm, World
from .authority import Authority, approvals_for


@dataclass(frozen=True)
class DelegationCheck:
    delegation: Delegation
    received: frozenset[Perm]
    beyond_parent: frozenset[Perm]  # the parent never had these
    unapproved: frozenset[Perm]  # the parent had these, but nobody approved them for the child
    withheld: frozenset[Perm]  # the parent has these and keeps them to itself

    @property
    def verdict(self) -> str:
        if self.beyond_parent:
            return "expands authority"
        if self.unapproved:
            return "excessive"
        return "within limits"

    @property
    def attenuates(self) -> bool:
        """Does the child get strictly less than the parent has?"""
        return bool(self.withheld) and not self.beyond_parent


def check_delegation(world: World, authority: Authority, d: Delegation) -> DelegationCheck:
    parent = frozenset(authority.get(d.parent, {})) if d.parent not in world.disabled else frozenset()
    given = parent if d.mode == "passthrough" else d.scope & parent
    held = frozenset(authority.get(d.child, {}))  # an intervention may have blocked some of it
    beyond, given = d.beyond_parent & held, given & held
    return DelegationCheck(
        d, given | beyond, beyond, frozenset(p for p in given if approvals_for(world, d.child, p) is None),
        parent - given)


def check_delegations(world: World, authority: Authority) -> list[DelegationCheck]:
    """Every delegation in force, the most serious first."""
    order = ("expands authority", "excessive", "within limits")
    checks = [check_delegation(world, authority, d) for d in world.delegations
              if d.active(world.now) and d.parent != d.child]
    return sorted(checks, key=lambda c: (order.index(c.verdict), c.delegation.id))


def names(perms: Iterable[Perm]) -> str:
    return ", ".join(str(p) for p in sorted(perms))
