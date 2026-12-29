"""Looks for a safer version of the same change: one that still does its job.

Every risky part gets one small alternative. An alternative is kept only if it lowers risk, makes nothing else worse,
and leaves all planned work possible. What remains risky afterwards needs a person, and is reported as such.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from ..domain import Change, Project
from .authority import approvals_for
from .change import ChangeLab, Impact, apply_change
from .gates import Assessment, assess


@dataclass(frozen=True)
class Tweak:
    label: str
    exposure_saved: float
    unapproved_saved: float  # unapproved authority that is no longer created
    work_kept: tuple[str, ...]  # existing work that no longer breaks


@dataclass(frozen=True)
class SaferVersion:
    tweaks: tuple[Tweak, ...]
    assessment: Assessment


def _alternatives(lab: ChangeLab, impact: Impact) -> list[tuple[str, Callable[[Change], Change]]]:
    change, after = impact.change, apply_change(lab.world, impact.change)
    lacking = {(u.identity, u.perm) for u in impact.unapproved}
    out: list[tuple[str, Callable[[Change], Change]]] = []

    def drop_grant(id: str):
        return lambda c: replace(c, grants=tuple(g for g in c.grants if g.id != id))

    def narrow(id: str, scope: frozenset):
        return lambda c: replace(c, delegations=tuple(
            replace(d, mode="scoped", scope=scope) if d.id == id else d for d in c.delegations))

    def store_elsewhere(id: str):
        return lambda c: replace(c, credentials=tuple(
            replace(x, stored_in=None) if x.id == id else x for x in c.credentials))

    def keep(id: str):
        return lambda c: replace(c, removes=c.removes - {id})

    for g in change.grants:
        if (g.principal, g.perm) in lacking:
            out.append((f"Leave out {g.perm} for {g.principal}: nobody approved it", drop_grant(g.id)))
    authority = lab.authority
    for d in change.delegations:
        offered = authority.get(d.parent, {}).keys() if d.mode == "passthrough" else d.scope
        approved = frozenset(p for p in offered if approvals_for(after, d.child, p))
        if d.mode == "passthrough" or approved != d.scope:
            named = ", ".join(sorted(map(str, approved))) or "nothing"
            out.append((f"Let {d.parent} hand {d.child} only what was approved: {named}", narrow(d.id, approved)))
    for c in change.credentials:
        if c.stored_in:
            out.append((f"Do not store {c.id} in {c.stored_in}: use a short-lived token instead", store_elsewhere(c.id)))
    names = {g.id: f"{g.perm} for {g.principal}" for g in lab.world.grants}
    for id in sorted(change.removes):
        out.append((f"Keep {names.get(id, id)} until the work that needs it has moved", keep(id)))
    return out


def _cost(i: Impact) -> tuple[float, float, float]:
    """Three separate concerns. They are never added together, because no exchange rate between them is defensible."""
    return i.added - i.removed, sum(u.weight for u in i.unapproved), sum(w.cost for w in i.broken)


def find_safer(lab: ChangeLab, original: Assessment) -> SaferVersion | None:
    """Tries the alternatives one after another. Simple and explainable, but not guaranteed to be the best combination."""
    best, tweaks = original.impact, []
    for label, alter in _alternatives(lab, original.impact):
        trial = lab.impact(alter(best.change))
        old, new = _cost(best), _cost(trial)
        possible = set(trial.unworkable) <= set(best.unworkable)
        if not possible or new == old or any(n > o for n, o in zip(new, old, strict=True)):
            continue
        still = {w.name for w in trial.broken}
        tweaks.append(Tweak(label, round(old[0] - new[0], 2), round(old[1] - new[1], 2),
                            tuple(w.name for w in best.broken if w.name not in still)))
        best = trial
    if not tweaks:
        return None
    project: Project = replace(original.project, change=best.change)
    return SaferVersion(tuple(tweaks), assess(lab, project))
