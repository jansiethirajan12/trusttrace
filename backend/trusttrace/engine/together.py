"""SEVERAL PROJECTS AT ONCE: what do planned changes do together that none of them does alone?

Each project is judged against the company as it is today. Two projects can both pass and still open a route once both are
live: one hands out a power that is harmless today, the other puts something behind it. So all of them are applied to one
copy, and whatever no single assessment showed is reported, with the projects it takes.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from ..domain import Change, Project
from .change import ChangeError, ChangeLab, Impact
from .gates import Assessment, assess

LISTS = ("nodes", "grants", "delegations", "credentials", "approvals", "dependencies", "workflows")


@dataclass(frozen=True)
class Interaction:
    """Something that appears only if several of the projects go live."""

    kind: str  # new-reach, unapproved, stops, impossible
    subject: str
    detail: str
    projects: tuple[str, ...]  # all of these are needed; leaving out any one of them avoids it
    route: tuple[str, ...] = ()


@dataclass(frozen=True)
class Together:
    alone: tuple[Assessment, ...]
    joint: Assessment
    interactions: tuple[Interaction, ...]


def merge(projects: Sequence[Project]) -> Change:
    """One change that contains all of them. Two plans may both name a new item, but must describe it in the same way."""
    parts: dict[str, tuple] = {}
    for name in LISTS:
        seen: dict[object, object] = {}
        for p in projects:
            for item in getattr(p.change, name):
                key = getattr(item, "id", item)
                if seen.setdefault(key, item) != item:
                    raise ChangeError(f"{key} is described differently in two of the projects")
        parts[name] = tuple(seen.values())
    return Change(**parts, removes=frozenset().union(*(p.change.removes for p in projects)))


def _facts(i: Impact) -> dict[tuple[str, str, str], tuple[str, ...]]:
    """Everything a person would want to know, in a form that can be compared: (kind, subject, detail) -> example route."""
    out: dict[tuple[str, str, str], tuple[str, ...]] = {}
    for r in i.reach:
        for target in r.new_targets:
            route = next((tuple(p.nodes) for p in r.new_paths if p.nodes[-1] == target), ())
            out[("new-reach", r.identity, target)] = route
    out |= {("unapproved", u.identity, str(u.perm)): u.chain for u in i.unapproved}
    out |= {("stops", w.service or "undocumented work", w.name): () for w in i.broken}
    return out | {("impossible", "planned work", name): () for name in i.unworkable}


def assess_together(lab: ChangeLab, projects: Sequence[Project]) -> Together:
    if len({p.id for p in projects}) != len(projects) or len(projects) < 2:
        raise ChangeError("choose at least two different projects")

    def all_of(some: Sequence[Project]) -> Project:
        return replace(some[0], id="prj-together", name="All chosen projects together", summary="", change=merge(some),
                       evidence=frozenset().union(*(p.evidence for p in some)))

    alone = tuple(assess(lab, p) for p in projects)
    joint = assess(lab, all_of(projects))
    known = {fact for a in alone for fact in _facts(a.impact)}
    fresh = {fact: route for fact, route in _facts(joint.impact).items() if fact not in known}
    needed: dict[tuple, list[str]] = {fact: [] for fact in fresh}
    if fresh:
        for p in projects:  # leave each one out in turn: whatever disappears needed it
            rest = [x for x in projects if x is not p]
            still = _facts(lab.impact(merge(rest))) if len(rest) > 1 else {}
            for fact in fresh:
                if fact not in still:
                    needed[fact].append(p.id)
    return Together(alone, joint, tuple(sorted(
        (Interaction(*fact, tuple(needed[fact]), route) for fact, route in fresh.items()),
        key=lambda x: (x.kind, x.subject, x.detail))))
