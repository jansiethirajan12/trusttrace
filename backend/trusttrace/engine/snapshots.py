"""Compares two stored states of the company: what exists now that did not before, and who gained or lost power.

This differs from `graph.compare`, which looks at two dates within ONE state. Records can be corrected or deleted
later, so only a stored state shows what was really on record at the time.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import Config
from ..domain import Perm, World
from .authority import approvals_for, effective_authority, perm_weight
from .discovery import Discovery
from .graph import Edge, compare, graph_at

FIELDS = ("owner", "status", "purpose", "criticality", "data_class", "runs_as", "vendor", "registered")


@dataclass(frozen=True)
class FieldChange:
    id: str
    field: str
    before: object
    after: object


@dataclass(frozen=True)
class Power:
    """One permission somebody gained or lost. `approved` is judged in the state in which they hold it."""

    perm: Perm
    approved: bool
    weight: float


@dataclass(frozen=True)
class PowerChange:
    identity: str
    gained: tuple[Power, ...]
    lost: tuple[Power, ...]
    no_longer_approved: tuple[Power, ...] = ()  # still held, but the approval is gone
    now_approved: tuple[Power, ...] = ()

    @property
    def unapproved_gain(self) -> float:
        return round(sum(p.weight for p in (*self.gained, *self.no_longer_approved) if not p.approved), 2)


@dataclass(frozen=True)
class Comparison:
    new_nodes: tuple[str, ...]
    gone_nodes: tuple[str, ...]
    changed_nodes: tuple[FieldChange, ...]
    new_edges: tuple[Edge, ...]
    gone_edges: tuple[Edge, ...]
    changed_edges: tuple[tuple[Edge, Edge], ...]
    power: tuple[PowerChange, ...]  # largest unapproved gain first


def compare_states(before: Discovery, after: Discovery, cfg: Config | None = None) -> Comparison:
    cfg = cfg or Config()
    old, new = before.world, after.world
    then, now = graph_at(before), graph_at(after)
    edges = compare(then, now)
    earlier = {(*e.key, e.status): e for e in then.edges}
    # More log lines about the same connection are not a change, and a guess is reworded whenever there are more of them
    changed = tuple((earlier[*e.key, e.status], e) for e in edges.changed_edges
                    if e.kind != "possible_link" and earlier[*e.key, e.status].detail != e.detail)
    return Comparison(
        new_nodes=tuple(sorted(new.nodes.keys() - old.nodes.keys())),
        gone_nodes=tuple(sorted(old.nodes.keys() - new.nodes.keys())),
        changed_nodes=tuple(
            FieldChange(id, f, getattr(old.nodes[id], f), getattr(new.nodes[id], f))
            for id in sorted(old.nodes.keys() & new.nodes.keys()) for f in FIELDS
            if getattr(old.nodes[id], f) != getattr(new.nodes[id], f)),
        new_edges=edges.new_edges, gone_edges=edges.gone_edges, changed_edges=changed, power=_power(old, new, cfg))


def _power(old: World, new: World, cfg: Config) -> tuple[PowerChange, ...]:
    held, holds = effective_authority(old), effective_authority(new)

    def describe(world: World, who: str, perms) -> tuple[Power, ...]:
        return tuple(Power(p, bool(approvals_for(world, who, p)), perm_weight(world, p, cfg)) for p in sorted(perms))

    out = []
    for who in held.keys() | holds.keys():
        was, is_now = held.get(who, {}).keys(), holds.get(who, {}).keys()
        # The same power without its approval is a different situation, although nobody gained anything
        kept = [(a, b) for a, b in zip(describe(old, who, was & is_now), describe(new, who, was & is_now), strict=True)
                if a.approved != b.approved]
        change = PowerChange(who, describe(new, who, is_now - was), describe(old, who, was - is_now),
                             tuple(b for _, b in kept if not b.approved), tuple(b for _, b in kept if b.approved))
        if was != is_now or kept:
            out.append(change)
    return tuple(sorted(out, key=lambda c: (-c.unapproved_gain, c.identity)))
