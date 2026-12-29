"""Companies with known answers: the original one, one with random extra problems, and one with damaged records.

Problems here are placed without looking at how the engines work. Some are meant to be too hard to find.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from ..domain import Approval, Credential, Delegation, Event, Grant, GroundTruth, Node, Perm, World
from ..synth.catalog import AGENTS, APPS, DATA
from ..synth.generator import START, generate
from .protocol import GRADUAL_MIN_DAYS, GRADUAL_MIN_STEPS, LOST_APPROVALS, LOST_EVENTS, LOST_TRACES

ACTIONS = ("read", "read", "read", "write", "write", "deploy", "admin")


@dataclass(frozen=True)
class Losses:
    """Shares of the records that are missing."""

    events: float = LOST_EVENTS
    traces: float = LOST_TRACES
    approvals: float = LOST_APPROVALS


@dataclass(frozen=True)
class Case:
    dataset: str
    seed: int
    seen: World  # what the approaches get
    reality: World  # the same company with complete records; used only for judging
    truth: GroundTruth
    gradual: frozenset[str]  # identities whose unapproved authority grew step by step


def make_case(dataset: str, seed: int, lost: Losses | None = None) -> Case:
    """`lost` takes records away from any data set. The damaged one always has the losses that the protocol fixed."""
    lost = Losses() if dataset == "damaged" else lost
    world, truth = generate(seed, identity_problems=False)
    # Without an owner from the start, so this identity was never in an approved state
    truth = replace(truth, drift_onset={**truth.drift_onset, "wl:batch-runner-03": START})
    gradual = {"wl:batch-runner-03"}
    if dataset != "company":
        extra = _Extra(world, truth, random.Random(f"problems-{seed}"))
        world, truth, more = extra.build()
        gradual |= more
    seen = _damage(world, random.Random(f"damage-{seed}"), lost) if lost else world
    return Case(dataset, seed, seen, world, truth, frozenset(gradual))


class _Extra:
    def __init__(self, world: World, truth: GroundTruth, rng: random.Random):
        self.w, self.t, self.r = world, truth, rng
        self.nodes = dict(world.nodes)
        self.grants, self.delegations = list(world.grants), list(world.delegations)
        self.approvals, self.credentials = list(world.approvals), list(world.credentials)
        self.events = list(world.events)
        self.unregistered, self.links = set(truth.unregistered), set(truth.hidden_links)
        self.inflated, self.lineage, self.onset = set(truth.inflated), dict(truth.lineage), dict(truth.drift_onset)
        self.gradual: set[str] = set()
        self.count = 0
        touched = set(truth.drift_onset) | {x for pair in truth.hidden_links for x in pair}
        self.free = sorted(n.id for n in world.nodes.values()
                           if n.id.startswith(("svc:", "ci:", "wl:", "int:")) and n.id not in touched)
        rng.shuffle(self.free)

    def build(self) -> tuple[World, GroundTruth, set[str]]:
        self._direct_excess()
        self._handed_down()
        self._quiet_links()
        self._harmless()
        order = sorted(self.events, key=lambda e: (e.ts, e.actor, e.target, e.action))
        world = replace(self.w, nodes=self.nodes, grants=tuple(self.grants), delegations=tuple(self.delegations),
                        approvals=tuple(self.approvals), credentials=tuple(self.credentials), projects=(),
                        events=tuple(replace(e, id=f"ev-{i:05}") for i, e in enumerate(order, 1)))
        truth = GroundTruth(frozenset(self.unregistered), frozenset(self.links), frozenset(self.inflated), self.lineage,
                            self.onset)
        return world, truth, self.gradual

    # --- helpers ---
    def _id(self, kind: str) -> str:
        self.count += 1
        return f"{kind}-x{self.count:03}"

    def _day(self, first: float = 10, last: float = 170) -> datetime:
        return START + timedelta(days=self.r.uniform(first, last))

    def _perm(self, who: str) -> Perm:
        """Anything this identity does not hold or have approved yet."""
        have = {g.perm for g in self.grants if g.principal == who} | {
            p for a in self.approvals if a.subject == who for p in a.scope}
        while True:
            perm = (Perm(f"data:{self.r.choice(sorted(DATA))}", self.r.choice(("read", "write"))) if self.r.random() < 0.3
                    else Perm(f"app:{self.r.choice(sorted(set(APPS) - {'legacy-billing'}))}", self.r.choice(ACTIONS)))
            if perm not in have:
                return perm

    def _event(self, ts: datetime, actor: str, perm: Perm, trace: str | None = None) -> None:
        if ts < self.w.now:
            self.events.append(Event("", ts, "service-log", "access", actor, perm.resource, perm.action,
                                     f"cred:{actor.split(':', 1)[1]}", trace or self._id("tr")))

    def _uses(self, who: str, perm: Perm, since: datetime, every: float) -> None:
        t = since + timedelta(days=self.r.uniform(0.1, every))
        while t < self.w.now:
            self._event(t, who, perm)
            t += timedelta(days=self.r.uniform(0.4, 1.6) * every)

    def _grant(self, who: str, perm: Perm, at: datetime, approved_after: float | None = None) -> None:
        self.grants.append(Grant(self._id("grant"), who, perm, at))
        if approved_after is not None:
            self._approve(who, perm, at + timedelta(days=approved_after))

    def _approve(self, who: str, perm: Perm, at: datetime) -> None:
        owner = self.nodes[who].owner or "human:security-board"
        self.approvals.append(Approval(self._id("appr"), who, owner, frozenset({perm}), at))

    # --- problems ---
    def _direct_excess(self) -> None:
        """Six identities get permissions nobody approved: three at once, three step by step. Half of them are never used."""
        for n in range(6):
            who, steps = self.free.pop(), self.r.randint(1, 5)
            if n % 2:
                steps = max(steps, GRADUAL_MIN_STEPS)
                first, gap = self._day(5, 60), self.r.uniform(15, 25)
                days = [first + timedelta(days=gap * i) for i in range(steps)]
            else:
                days = [self._day()] * steps
            for at in days:
                if at >= self.w.now:
                    continue
                perm = self._perm(who)
                self._grant(who, perm, at)
                if self.r.random() < 0.5:
                    self._uses(who, perm, at, 12)
            self.inflated.add(who)
            self.onset[who] = days[0]
            if len(days) >= GRADUAL_MIN_STEPS and days[-1] - days[0] >= timedelta(days=GRADUAL_MIN_DAYS):
                self.gradual.add(who)

    def _handed_down(self) -> None:
        """Four chains of new agents, one to three long, pass on a permission that was approved only at the top."""
        roots = self.r.sample(sorted(AGENTS), 4)
        for n, root in enumerate(roots):
            parent = f"agent:{root}"
            approved = {p for a in self.approvals if a.subject == parent for p in a.scope}
            perm = self.r.choice(sorted(g.perm for g in self.grants if g.principal == parent and g.perm in approved))
            chain, at = [self.nodes[parent].owner, parent], self._day(10, 120)
            for _ in range(self.r.randint(1, 3)):
                child = self._id("agent:helper")
                if n % 2:  # nobody registered this agent; only the token service noticed it
                    self.events.append(Event("", at, "token-service", "token.minted", parent, child, "delegate",
                                             f"cred:{parent.split(':', 1)[1]}", scope=frozenset({perm})))
                    self.unregistered.add(child)
                    self.links.add((parent, child))
                else:
                    self.nodes[child] = Node(child, "sub_agent", child.split(":", 1)[1], at, owner=self.nodes[parent].owner
                                             if parent in self.nodes else chain[0], purpose="helper", monitored=0.5)
                    self.credentials.append(Credential(f"cred:{child.split(':', 1)[1]}", child, at))
                    self.delegations.append(Delegation(self._id("dlg"), parent, child, "scoped", at, frozenset({perm})))
                chain.append(child)
                self._uses(child, perm, at, self.r.choice((8, 30)))
                self.inflated.add(child)
                self.onset[child] = at
                self.lineage[(child, perm)] = tuple(chain)
                parent, at = child, at + timedelta(days=self.r.uniform(0.5, 10))

    def _quiet_links(self) -> None:
        """Six undeclared caller pairs. Some leave few traces, and some are too slow for a timing check."""
        for _ in range(6):
            x, y = self.free.pop(), self.free.pop()
            self.links.add((x, y))
            px, py = (Perm(f"app:{a}", "read") for a in self.r.sample(["wiki", "ticketing", "report-store", "crm"], 2))
            for who, perm in ((x, px), (y, py)):
                if not any(g.principal == who and g.perm == perm for g in self.grants):
                    self._grant(who, perm, START - timedelta(days=30), 0)
            traced, slowest = self.r.random() < 0.5, self.r.choice((4, 9, 25))
            for _ in range(self.r.randint(3, 20)):
                t, trace = self._day(1, 179), self._id("tr")
                self._event(t, x, px, trace)
                self._event(t + timedelta(seconds=self.r.uniform(1, slowest)), y, py, trace if traced else None)

    def _harmless(self) -> None:
        """Things that look like problems and are not. Reporting them is a false alarm."""
        for _ in range(3):  # approved changes; the paperwork arrives a few days late
            who = self.free.pop()
            perm = self._perm(who)
            at = self._day(10, 160)
            self._grant(who, perm, at, self.r.uniform(0, 6))
            self._uses(who, perm, at, 15)
        for _ in range(2):  # approved new sub-agents
            parent = f"agent:{self.r.choice(sorted(AGENTS))}"
            perm = self.r.choice(sorted(g.perm for g in self.grants if g.principal == parent))
            child, at = self._id("agent:helper"), self._day(10, 150)
            self.nodes[child] = Node(child, "sub_agent", child.split(":", 1)[1], at, owner=self.nodes[parent].owner,
                                     purpose="helper", monitored=0.5)
            self.credentials.append(Credential(f"cred:{child.split(':', 1)[1]}", child, at))
            self.delegations.append(Delegation(self._id("dlg"), parent, child, "scoped", at, frozenset({perm})))
            self._approve(child, perm, at)
            self._uses(child, perm, at, 10)
        for _ in range(3):  # two jobs on one schedule that have nothing to do with each other
            x, y = self.free.pop(), self.free.pop()
            for who, app in ((x, "report-store"), (y, "wiki")):
                if not any(g.principal == who and g.perm == Perm(f"app:{app}", "read") for g in self.grants):
                    self._grant(who, Perm(f"app:{app}", "read"), START - timedelta(days=30), 0)
            for day in range(1, 178, self.r.choice((3, 7, 14))):
                t = START + timedelta(days=day, hours=4)
                self._event(t, x, Perm("app:report-store", "read"))
                self._event(t + timedelta(seconds=self.r.uniform(1, 5)), y, Perm("app:wiki", "read"))


def _damage(world: World, rng: random.Random, lost: Losses | None = None) -> World:
    lost = lost or Losses()
    events = [replace(e, trace=None) if e.trace and rng.random() < lost.traces else e
              for e in world.events if rng.random() >= lost.events]
    approvals = [a for a in world.approvals if rng.random() >= lost.approvals]
    return replace(world, events=tuple(events), approvals=tuple(approvals))


def as_of(world: World, at: datetime) -> World:
    """What the records contained on an earlier day. An approach may never use information from its future."""
    nodes = {n.id: replace(n, status="active", retired_at=None) if n.retired_at and n.retired_at > at else n
             for n in world.nodes.values() if n.created_at <= at}
    for e in reversed(world.events):  # undo later changes of owner, the last one first
        if e.type == "owner.changed" and e.ts > at and e.target in nodes and e.old_value:
            nodes[e.target] = replace(nodes[e.target], owner=e.old_value)

    def open_end(record):  # nobody knew on that day that it would end
        return replace(record, ended_at=None) if record.ended_at and record.ended_at > at else record

    return replace(
        world, now=at, nodes=nodes, projects=(), events=tuple(e for e in world.events if e.ts <= at),
        grants=tuple(open_end(g) for g in world.grants if g.granted_at <= at),
        delegations=tuple(open_end(d) for d in world.delegations if d.created_at <= at),
        approvals=tuple(a for a in world.approvals if a.granted_at <= at),
        dependencies=tuple(d for d in world.dependencies if d.since <= at),
        instances=tuple(open_end(i) for i in world.instances if i.started_at <= at),
        credentials=tuple(c for c in world.credentials if c.created_at <= at))
