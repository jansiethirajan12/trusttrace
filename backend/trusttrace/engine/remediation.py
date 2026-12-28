"""CONTAIN: try fixes on a copy of the company and find the smallest one that is effective and safe.

Nothing here touches a real system. The output is a recommendation for a person to consider.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace

from ..config import Config
from ..domain import Perm, World
from .attack import Rehearsal, permissions_on_paths, rehearse
from .authority import authority_inflation, effective_authority

AGENTS = ("ai_agent", "sub_agent")


@dataclass(frozen=True)
class Fix:
    kind: str
    identity: str = ""
    perm: Perm | None = None
    ref: str = ""  # delegation, application or credential id

    @property
    def label(self) -> str:
        return {
            "revoke-permission": f"Revoke {self.perm} from {self.identity}",
            "require-approval": f"Require human approval when {self.identity} uses {self.perm}",
            "time-limit": f"Let {self.perm} expire for {self.identity}",
            "restrict-tool": f"Block {self.identity} from {self.ref}",
            "disable-identity": f"Disable {self.identity}",
            "remove-delegation": f"Remove delegation {self.ref}",
            "rotate-credential": f"Rotate {self.ref}",
        }[self.kind]


NOTES = {
    "time-limit": "Exposure stays the same until the permission expires; figures show the state afterwards.",
    "require-approval": "The path still exists, but a person must approve its use.",
    "rotate-credential": "Evicts an attacker who holds the old secret. It removes no authority, and does not help "
                         "if the identity itself is hijacked.",
}


def apply_fix(world: World, fix: Fix) -> World:
    """Returns a changed COPY. The original world is read-only."""
    if fix.kind in ("revoke-permission", "time-limit"):
        return replace(world, denied=world.denied | {(fix.identity, fix.perm)})
    if fix.kind == "require-approval":
        return replace(world, gated=world.gated | {(fix.identity, fix.perm)})
    if fix.kind == "restrict-tool":
        blocked = {(fix.identity, Perm(fix.ref, a)) for a in ("read", "write", "deploy", "admin")}
        return replace(world, denied=world.denied | blocked)
    if fix.kind == "disable-identity":
        return replace(world, disabled=world.disabled | {fix.identity})
    if fix.kind == "remove-delegation":
        return replace(world, delegations=tuple(d for d in world.delegations if d.id != fix.ref))
    if fix.kind == "rotate-credential":
        return world
    raise ValueError(f"unknown fix: {fix.kind}")


@dataclass(frozen=True)
class Work:
    """A piece of legitimate work and everything it needs."""

    name: str
    needs: frozenset[tuple[str, Perm]]
    cost: float
    documented: bool


def legitimate_work(world: World, cfg: Config) -> list[Work]:
    """Documented workflows, plus regular activity that nobody wrote down.

    The second part matters: undocumented work is exactly what breaks when someone
    "just disables" an old account.
    """
    work = [Work(w.name, frozenset((s.principal, s.perm) for s in w.steps),
                 world.nodes[w.service].criticality, True) for w in world.workflows]
    covered = {need for w in work for need in w.needs}
    days: dict[tuple[str, Perm], set] = defaultdict(set)
    for e in world.events:
        if e.type == "access" and e.success:
            days[(e.actor, Perm(e.target, e.action))].add(e.ts.date())
    for (who, perm), used in days.items():
        if len(used) >= cfg.recurring_days and (who, perm) not in covered:
            work.append(Work(f"{who} regularly uses {perm}", frozenset({(who, perm)}),
                             world.nodes[perm.resource].criticality * cfg.undocumented_work_cost, False))
    return work


@dataclass(frozen=True)
class Outcome:
    fixes: tuple[Fix, ...]
    exposure_before: float
    exposure_after: float
    paths_before: int
    paths_after: int
    now_safe: tuple[str, ...]
    still_exposed: tuple[str, ...]
    broken: tuple[Work, ...]
    slowed: tuple[Work, ...]
    unapproved_removed: float  # unapproved authority removed across the whole company
    note: str

    @property
    def reduction(self) -> float:
        return 1 - self.exposure_after / self.exposure_before if self.exposure_before else 0.0

    @property
    def disruption(self) -> float:
        return sum(w.cost for w in self.broken)

    @property
    def safe(self) -> bool:
        return not self.broken and not self.slowed

    @property
    def label(self) -> str:
        return " + ".join(f.label for f in self.fixes)


class ContainmentLab:
    """Holds the 'before' picture so that every fix is compared against the same starting point."""

    def __init__(self, world: World, identity: str, cfg: Config | None = None, entry: str = "identity"):
        self.world, self.identity, self.cfg, self.entry = world, identity, cfg or Config(), entry
        self.before: Rehearsal = rehearse(world, identity, self.cfg)
        self.authority = effective_authority(world)
        self.work = [w for w in legitimate_work(world, self.cfg)
                     if all(p in self.authority[who] for who, p in w.needs)]
        self.unapproved = self._unapproved(world)

    def _unapproved(self, world: World) -> float:
        authority = effective_authority(world)
        return sum(authority_inflation(world, i, authority, self.cfg).unapproved for i in list(authority))

    def test(self, *fixes: Fix) -> Outcome:
        world = self.world
        for f in fixes:
            world = apply_fix(world, f)
        after = rehearse(world, self.identity, self.cfg)
        if self.entry == "credential" and any(f.kind == "rotate-credential" and f.identity == self.identity
                                              for f in fixes):
            after = replace(after, targets={}, paths=())
        authority = effective_authority(world)
        broken = tuple(w for w in self.work if any(p not in authority[who] for who, p in w.needs))
        slowed = tuple(w for w in self.work if w not in broken and w.needs & world.gated)
        open_now = set(after.targets)
        return Outcome(
            fixes, self.before.exposure, after.exposure, len(self.before.paths),
            sum(not p.gated for p in after.paths),
            tuple(t for t in self.before.targets if t not in open_now), tuple(sorted(open_now)),
            broken, slowed, round(self.unapproved - self._unapproved(world), 2),
            " ".join(NOTES[k] for k in sorted({f.kind for f in fixes}) if k in NOTES))

    def candidates(self) -> list[Fix]:
        """Every fix worth trying: anything on an attack path, or upstream in this identity's lineage."""
        fixes = [Fix("disable-identity", self.identity)]
        spots = permissions_on_paths(self.world, self.before)
        for perm, held in self.authority[self.identity].items():
            if (self.identity, perm) in spots:
                spots |= {(who, perm) for who in held.chain}
                fixes += [Fix("remove-delegation", ref=d) for d in held.delegations]
        for who, perm in spots:
            fixes += [Fix(k, who, perm) for k in ("revoke-permission", "require-approval", "time-limit")]
            if self.world.nodes[who].type in AGENTS:
                fixes.append(Fix("restrict-tool", who, ref=perm.resource))
        fixes += [Fix("rotate-credential", self.identity, ref=c)
                  for c in {e.credential for e in self.world.events if e.actor == self.identity} if c]
        return sorted(set(fixes), key=lambda f: f.label)

    def rank(self) -> list[Outcome]:
        """Safe fixes first; then most exposure removed; then the one that also cleans up most unapproved authority."""
        return sorted((self.test(f) for f in self.candidates()), key=self._order)

    @staticmethod
    def _order(o: Outcome):
        delayed = any(f.kind == "time-limit" for f in o.fixes)
        return (o.disruption, len(o.slowed), -round(o.reduction, 4), delayed, -o.unapproved_removed, o.label)

    def recommend(self) -> Outcome | None:
        """Smallest effective fix, preferring ones that break nothing.

        Greedy: take the best safe fix and add another only if it helps. This is fast and explainable
        but does not guarantee the best possible combination. If no safe fix is effective, return the
        least disruptive effective one; its `safe` flag is False, so a person must weigh the cost.
        """
        ranked = [o for o in self.rank() if o.reduction > 0 and o.fixes[0].kind != "rotate-credential"]
        safe = [o for o in ranked if o.safe]
        if safe:
            best = safe[0]
            while len(best.fixes) < self.cfg.max_changes:
                trials = [self.test(*best.fixes, o.fixes[0]) for o in safe if o.fixes[0] not in best.fixes]
                better = [t for t in trials if t.safe and t.exposure_after < best.exposure_after]
                if not better:
                    break
                best = min(better, key=self._order)
            if best.reduction >= self.cfg.minimum_reduction:
                return best
        return next((o for o in ranked if o.reduction >= self.cfg.minimum_reduction), None)
