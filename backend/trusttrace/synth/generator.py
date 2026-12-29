"""Builds the fictional company, its event logs and the ground truth.

The same seed always produces exactly the same company, so every result can be reproduced.
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from ..domain import (
    AgentInstance,
    Approval,
    Credential,
    Delegation,
    Dependency,
    Event,
    Grant,
    GroundTruth,
    Node,
    Perm,
    Scenario,
    Step,
    Workflow,
    World,
)
from . import catalog as c
from .projects import plan_projects

NOW = datetime(2026, 12, 1, tzinfo=UTC)
START = NOW - timedelta(days=180)
FOUNDED = START - timedelta(days=200)
RETIRED = NOW - timedelta(days=90)  # when legacy-billing was switched off


class Builder:
    def __init__(self, seed: int, trace_loss: float):
        self.rng = random.Random(seed)
        self.trace_loss = trace_loss  # share of events whose trace id never reached the log
        self.nodes: dict[str, Node] = {}
        self.grants: list[Grant] = []
        self.delegations: list[Delegation] = []
        self.credentials: list[Credential] = []
        self.approvals: list[Approval] = []
        self.dependencies: list[Dependency] = []
        self.workflows: list[Workflow] = []
        self.events: list[Event] = []
        self.unregistered: set[str] = set()
        self.hidden_links: set[tuple[str, str]] = set()
        self.inflated: set[str] = set()
        self.lineage: dict[tuple[str, Perm], tuple[str, ...]] = {}
        self.drift_onset: dict[str, datetime] = {}
        self.instances: list[AgentInstance] = []
        self.scenarios: list[Scenario] = []
        self.later = random.Random(f"identity-problems-{seed}")  # its own source, so adding to it changes nothing else
        self._trace = 0

    # --- small helpers -------------------------------------------------
    def node(self, id: str, type: str, **kw) -> None:
        self.nodes[id] = Node(id, type, id.split(":", 1)[1], kw.pop("created_at", FOUNDED), **kw)

    def grant(self, who: str, resource: str, action: str, at: datetime = FOUNDED, approved: bool = True) -> None:
        perm = Perm(resource, action)
        self.grants.append(Grant(f"grant-{len(self.grants) + 1:03}", who, perm, at))
        if approved:
            self.approve(who, {perm}, at)

    def approve(self, who: str, scope: set[Perm], at: datetime = FOUNDED) -> None:
        owner = self.nodes[who].owner or "human:security-board"
        self.approvals.append(Approval(f"appr-{len(self.approvals) + 1:03}", who, owner, frozenset(scope), at))

    def credential(self, who: str, stored_in: str | None = None) -> None:
        self.credentials.append(Credential(f"cred:{who.split(':', 1)[1]}", who, FOUNDED, stored_in=stored_in))

    def new_trace(self) -> str:
        self._trace += 1
        return f"tr-{self._trace:05}"

    def event(self, ts: datetime, source: str, actor: str, target: str, action: str, *,
              type: str = "access", trace: str | None = None, scope: frozenset[Perm] = frozenset(),
              credential: str | None = None, instance: str | None = None, old_value: str | None = None) -> None:
        if trace and self.rng.random() < self.trace_loss:
            trace = None
        cred = credential or (None if actor.startswith("human:") else f"cred:{actor.split(':', 1)[1]}")
        self.events.append(Event("", ts, source, type, actor, target, action, cred, trace, True, scope, instance, old_value))

    def times(self, every_days: float, start: datetime = START, end: datetime = NOW):
        """Irregular moments, on average one per `every_days`."""
        t = start + timedelta(days=self.rng.random() * every_days)
        while t < end:
            yield t
            t += timedelta(days=self.rng.uniform(0.4, 1.6) * every_days)

    # --- the ordinary company ------------------------------------------
    def company(self) -> None:
        r = self.rng
        names = [f"{f.lower()}-{last.lower()}" for last in c.LAST for f in c.FIRST]
        people = ["mara-lindqvist"] + r.sample(names[1:], 39)
        for i, name in enumerate(people):
            self.node(f"human:{name}", "human", purpose=c.DEPARTMENTS[i % 6])
        self.people = list(self.nodes)

        for name, cls in c.DATA.items():
            self.node(f"data:{name}", "data_asset", data_class=cls, criticality=4 if cls == "restricted" else 3)
        for name, (crit, data) in c.APPS.items():
            app, svc = f"app:{name}", f"svc:{name}"
            self.node(svc, "service_account", owner=r.choice(self.people), purpose=f"runs {name}",
                      monitored=round(r.uniform(0.5, 1), 2))
            self.node(app, "application", owner=self.nodes[svc].owner, criticality=crit, runs_as=svc)
            self.credential(svc, "app:secrets-hub" if name in ("payments-core", "identity-broker") else None)
            for d in data:
                self.dependencies.append(Dependency(app, f"data:{d}", FOUNDED))
                self.grant(svc, f"data:{d}", "read")
        for name, (crit, apps) in c.SERVICES.items():
            self.node(f"service:{name}", "business_service", criticality=crit, owner=r.choice(self.people))
            for a in apps:
                self.dependencies.append(Dependency(f"service:{name}", f"app:{a}", FOUNDED))

        deployable = ["web-store", "mobile-api", "wiki", "crm", "ticketing", "ml-platform", "analytics-lake",
                      "marketing-studio", "notify-gateway", "procurement"]
        ci_names = ["web-release", "mobile-release", *[f"build-{i:02}" for i in range(1, 9)]]
        for name, app in zip(ci_names, deployable, strict=True):
            ci = f"ci:{name}"
            self.node(ci, "service_account", owner=r.choice(self.people), purpose=f"deploys {app}", monitored=0.6)
            self.credential(ci, "app:ci-forge")
            self.grant(ci, f"app:{app}", "deploy")
        calm = ["report-store", "wiki", "ticketing", "notify-gateway", "analytics-lake", "ml-platform"]
        for i in range(1, 13):
            wl = f"wl:batch-runner-{i:02}"
            self.node(wl, "cloud_workload", owner=r.choice(self.people), purpose="scheduled batch work", monitored=0.5)
            self.credential(wl)
            self.grant(wl, f"app:{r.choice(calm)}", "read")
        for i in range(1, 4):
            m = f"machine:gateway-{i}"
            self.node(m, "service_account", owner=r.choice(self.people), purpose="network gateway", monitored=0.8)
            self.credential(m)
            self.grant(m, "app:notify-gateway", "read")
        for vendor, (integration, app) in c.VENDORS.items():
            self.node(f"vendor:{vendor}", "vendor")
            self.node(f"int:{integration}", "service_account", owner=r.choice(self.people), monitored=0.4,
                      purpose=f"{vendor} integration", vendor=f"vendor:{vendor}")
            self.credential(f"int:{integration}", f"app:{app}")
            self.grant(f"int:{integration}", f"app:{app}", "read")

        by_dept = {"finance": ["settlement-engine", "report-store"], "operations": ["shipping-hub", "claims-portal"],
                   "engineering": ["ci-forge", "wiki"], "people": ["hr-suite", "wiki"],
                   "marketing": ["marketing-studio", "crm"], "security": ["identity-broker", "ticketing"]}
        for h in self.people:
            for app in by_dept[self.nodes[h].purpose]:
                self.grant(h, f"app:{app}", "read")

        for parent, subs in c.AGENTS.items():
            pid = f"agent:{parent}"
            owner = "human:mara-lindqvist" if parent == "ops-orchestrator" else r.choice(self.people)
            self.node(pid, "ai_agent", owner=owner, purpose=f"{parent} coordination", monitored=0.7)
            self.credential(pid)
            for app, action in c.PARENT_APPS[parent]:
                self.grant(pid, f"app:{app}", action)
            for sub, apps in subs:
                sid = f"agent:{sub}"
                self.node(sid, "sub_agent", owner=owner, purpose=sub.replace("-", " "), monitored=0.5)
                self.credential(sid)
                scope = frozenset(Perm(f"app:{a}", "read") for a in apps)
                if scope:
                    self.approve(sid, set(scope))
                mode = "passthrough" if sub in ("reconcile-assistant", "doc-summariser") else "scoped"
                self.delegations.append(Delegation(
                    f"dlg-{len(self.delegations) + 1:02}", pid, sid, mode, FOUNDED, scope))

    def background_activity(self) -> None:
        """Ordinary work. Sensitive actions are used rarely; reads are used often."""
        approved = {(a.subject, p) for a in self.approvals for p in a.scope}
        for g in list(self.grants):
            human = g.principal.startswith("human:")
            every = 14 if human else 25 if g.perm.action in ("admin", "deploy", "write") else 5
            if (g.principal, g.perm) not in approved:
                every = 40  # excess permissions are typically held but seldom used
            source = "app-access-log" if human else "cicd-log" if g.principal.startswith("ci:") else "service-log"
            for t in self.times(every, max(START, g.granted_at)):  # nobody can use what they do not hold yet
                self.event(t, source, g.principal, g.perm.resource, g.perm.action, trace=self.new_trace())
        for d in self.delegations:
            for t in self.times(4):
                tr = self.new_trace()
                self.event(t, "agent-tool-log", d.parent, d.child, "invoke", type="agent.invoked", trace=tr)
                for p in sorted(d.scope):
                    self.event(t + timedelta(seconds=self.rng.uniform(1, 6)), "agent-tool-log",
                               d.child, p.resource, p.action, trace=tr)

    # --- planted problems ----------------------------------------------
    def forgotten_agent(self) -> None:
        """Signature demo: an unregistered agent holding admin rights it never needed."""
        orch, rec, swp = "agent:ops-orchestrator", "agent:reconcile-assistant", "agent:ledger-sweeper"
        pay, rep, stl = "app:payments-core", "app:report-store", "app:settlement-engine"
        self.approve(rec, {Perm(pay, "read"), Perm(stl, "read"), Perm(rep, "write")})
        born = NOW - timedelta(days=75)
        scope = frozenset({Perm(pay, "read"), Perm(pay, "admin"), Perm(rep, "write")})
        self.event(born, "token-service", rec, swp, "delegate", type="token.minted", scope=scope)
        for day in range(75):
            t = born + timedelta(days=day, hours=2, seconds=self.rng.uniform(30, 600))
            tr = self.new_trace()
            self.event(t, "agent-tool-log", rec, stl, "read", trace=tr)
            self.event(t + timedelta(seconds=3), "agent-tool-log", swp, pay, "read", trace=tr)
            self.event(t + timedelta(seconds=9), "agent-tool-log", swp, rep, "write", trace=tr)
        mara = "human:mara-lindqvist"
        self.unregistered.add(swp)
        self.hidden_links.add((rec, swp))
        self.inflated |= {rec, swp}
        self.drift_onset |= {rec: FOUNDED, swp: born}
        for p in scope:
            self.lineage[(swp, p)] = (mara, orch, rec, swp)
        self.lineage[(rec, Perm(pay, "admin"))] = (mara, orch, rec)
        self.workflows += [
            Workflow("wf-recovery", "Payment batch recovery", "service:customer-payments",
                     (Step(orch, Perm(pay, "admin")),)),
            Workflow("wf-settlement", "Daily settlement check", "service:daily-settlement",
                     (Step(orch, Perm(stl, "read")), Step(rec, Perm(stl, "read")))),
        ]

    def other_scenarios(self) -> None:
        # 1. Sub-agent inherits everything its parent can do, including HR write access
        summ, cons = "agent:doc-summariser", "agent:concierge"
        self.inflated.add(summ)
        self.drift_onset[summ] = FOUNDED
        self.lineage[(summ, Perm("app:hr-suite", "write"))] = (self.nodes[cons].owner, cons, summ)
        # 2. The application was retired; its account still works
        app = "app:legacy-billing"
        self.nodes[app] = replace(self.nodes[app], status="decommissioned", retired_at=RETIRED)
        self.drift_onset["svc:legacy-billing"] = RETIRED
        # 3. A mobile build pipeline can deploy to payments
        self.grant("ci:mobile-release", "app:payments-core", "deploy", NOW - timedelta(days=60), approved=False)
        self.inflated.add("ci:mobile-release")
        self.drift_onset["ci:mobile-release"] = NOW - timedelta(days=60)
        # 4. A vendor integration became administrator of the shipping application
        self.grant("int:courierlink-sync", "app:shipping-hub", "admin", NOW - timedelta(days=90), approved=False)
        self.inflated.add("int:courierlink-sync")
        self.drift_onset["int:courierlink-sync"] = NOW - timedelta(days=90)
        # 5. Slow accumulation: one small extra permission every three weeks, and no owner
        wl = "wl:batch-runner-03"
        self.nodes[wl] = replace(self.nodes[wl], owner=None)
        for i, a in enumerate(["wiki", "ticketing", "report-store", "crm", "procurement", "shipping-hub", "web-store"]):
            self.grant(wl, f"app:{a}", "write" if i > 3 else "read", START + timedelta(days=21 * (i + 1)), False)
        self.inflated.add(wl)
        self.drift_onset[wl] = START + timedelta(days=21)
        # 7. A marketing agent reads payroll
        cw = "agent:campaign-writer"
        self.grant(cw, "data:payroll", "read", NOW - timedelta(days=30), approved=False)
        self.inflated.add(cw)
        self.drift_onset[cw] = NOW - timedelta(days=30)
        # 8. The secrets hub holds powerful credentials; a build account can administer it
        self.grant("ci:build-08", "app:secrets-hub", "admin", NOW - timedelta(days=100), approved=False)
        self.inflated.add("ci:build-08")
        self.drift_onset["ci:build-08"] = NOW - timedelta(days=100)

        for svc, app in [("online-store", "web-store"), ("online-store", "mobile-api"),
                         ("freight-delivery", "shipping-hub"), ("workforce", "hr-suite"),
                         ("customer-payments", "payments-core"), ("claims-handling", "claims-portal")]:
            steps = tuple(Step(f"svc:{app}", Perm(f"data:{d}", "read")) for d in c.APPS[app][1])
            self.workflows.append(Workflow(f"wf-{app}", f"{app} data access", f"service:{svc}", steps))
        self.workflows += [
            Workflow("wf-web-release", "Web store release", "service:online-store",
                     (Step("ci:web-release", Perm("app:web-store", "deploy")),)),
            Workflow("wf-courier", "Courier status import", "service:freight-delivery",
                     (Step("int:courierlink-sync", Perm("app:shipping-hub", "read")),)),
        ]

    def slow_changes(self) -> None:
        """Problems that appear over time, plus a properly governed change that must NOT be flagged."""
        # A credential past its expiry date is still in use
        expired, feed = NOW - timedelta(days=40), "int:supplynet-feed"
        self.credentials = [replace(c, expires_at=expired) if c.subject == feed else c for c in self.credentials]
        self.drift_onset[feed] = expired
        # Two owner changes: the first was approved within days, the second never was
        for machine, days, approved in [("machine:gateway-1", 80, True), ("machine:gateway-2", 70, False)]:
            ts = NOW - timedelta(days=days)
            old_owner = self.nodes[machine].owner
            new_owner = next(h for h in self.people if h != old_owner)
            self.nodes[machine] = replace(self.nodes[machine], owner=new_owner)
            self.event(ts, "registry-log", new_owner, machine, "take-ownership", type="owner.changed", old_value=old_owner)
            if approved:
                self.approve(machine, {Perm("app:notify-gateway", "read")}, ts + timedelta(days=3))
            else:
                self.drift_onset[machine] = ts

    def hidden_callers(self) -> None:
        """Hidden links of varying difficulty, plus a decoy that only looks like a link."""
        r = self.rng
        runners = [f"wl:batch-runner-{i:02}" for i in range(4, 13)]
        r.shuffle(runners)
        # Easy: a shared trace id. The caller is an unregistered workload.
        ghost = "wl:shadow-exporter"
        self.unregistered.add(ghost)
        self.inflated.add(ghost)
        self._linked(runners[0], ghost, "app:analytics-lake", with_trace=True, count=20)
        self.drift_onset[ghost] = min(e.ts for e in self.events if e.actor == ghost)
        self._linked(runners[1], runners[2], "app:wiki", with_trace=True, count=12)
        # Hard: timing is the only clue.
        self._linked(runners[3], runners[4], "app:ticketing", with_trace=False, count=14)
        self._linked(runners[5], runners[6], "app:wiki", with_trace=False, count=6)
        self._ensure_read(runners[7], "app:report-store")
        self._ensure_read(runners[8], "app:wiki")
        # Decoy: two unrelated jobs that happen to share a schedule. Not a real link.
        for day in range(0, 60, 4):
            t = NOW - timedelta(days=day + 1) + timedelta(hours=4)
            self.event(t, "service-log", runners[7], "app:report-store", "read", trace=self.new_trace())
            self.event(t + timedelta(seconds=r.uniform(1, 5)), "service-log", runners[8], "app:wiki", "read",
                       trace=self.new_trace())

    def _ensure_read(self, who: str, app: str) -> None:
        if not any(g.principal == who and g.perm == Perm(app, "read") for g in self.grants):
            self.grant(who, app, "read")

    def _linked(self, parent: str, child: str, app: str, *, with_trace: bool, count: int) -> None:
        self.hidden_links.add((parent, child))
        self._ensure_read(parent, "app:notify-gateway")
        if child in self.nodes:
            self._ensure_read(child, app)
        for _ in range(count):
            t = NOW - timedelta(days=self.rng.uniform(1, 100))
            tr = self.new_trace()
            self.event(t, "service-log", parent, "app:notify-gateway", "read", trace=tr)
            self.event(t + timedelta(seconds=self.rng.uniform(1, 6)), "service-log", child, app, "read",
                       trace=tr if with_trace else self.new_trace())

    # --- problems of agents, credentials and running copies --------------
    def plant(self, rule: str, subject: str, story: str) -> None:
        self.scenarios.append(Scenario(rule, subject, story))

    def identity_problems(self) -> None:
        r, read = self.later, "read"
        moments = lambda n, longest: sorted(NOW - timedelta(days=r.uniform(0.5, longest)) for _ in range(n))  # noqa: E731

        # Two agents that delegate to each other. Nobody gains anything, but nobody can say who was first
        lead, finder = "agent:growth-lead", "agent:segment-finder"
        self.delegations.append(Delegation(f"dlg-{len(self.delegations) + 1:02}", finder, lead, "scoped",
                                           NOW - timedelta(days=45), frozenset({Perm("app:crm", read)})))
        self.plant("circular-trust", lead, "growth-lead and segment-finder delegate to each other")

        # An agent hands on a permission that it never had
        insight, maker, lake = "agent:insight-lead", "agent:chart-maker", Perm("app:analytics-lake", "write")
        since = NOW - timedelta(days=38)
        self.event(since, "token-service", insight, maker, "delegate", type="token.minted", scope=frozenset({lake}))
        for t in moments(6, 37):
            self.event(t, "agent-tool-log", maker, *lake)
        self.inflated.add(maker)
        self.drift_onset[maker] = since
        self.lineage[(maker, lake)] = (self.nodes[insight].owner, insight, maker)
        self.plant("authority-expansion", maker, "insight-lead issues a token for write access that it never had")
        self.plant("undeclared-delegation", maker, "that token appears only in the token log")

        # A sub-agent works with its parent's credential instead of its own
        runner = "agent:query-runner"
        for t in moments(8, 20):
            self.event(t, "agent-tool-log", runner, "app:analytics-lake", read, credential="cred:insight-lead")
        self.plant("credential-misuse", runner, "query-runner uses the credential of insight-lead")

        # A second credential of an agent, forgotten long ago
        old = "cred:dev-companion-old"
        self.credentials.append(Credential(old, "agent:dev-companion", FOUNDED))
        self.event(NOW - timedelta(days=130), "agent-tool-log", "agent:dev-companion", "app:wiki", read, credential=old)
        self.plant("dormant-credential", "agent:dev-companion", "an old credential, last used 130 days ago")
        for app, (_, data) in c.APPS.items():
            if not data:  # these accounts have nothing to read, so the generator lets them do nothing
                self.plant("dormant-credential", f"svc:{app}", "an account that never does anything")

        # Deploy rights on payments, given in a hurry without approval and taken back five weeks later. Solved, not forgotten
        release, pay = "ci:web-release", Perm("app:payments-core", "deploy")
        given, taken = NOW - timedelta(days=110), NOW - timedelta(days=75)
        self.grants.append(Grant(f"grant-{len(self.grants) + 1:03}", release, pay, given, ended_at=taken))
        for days in (108, 101, 94, 87, 80):
            self.event(NOW - timedelta(days=days), "ci-log", release, *pay)
        self.drift_onset[release] = given

        # A batch job reads the personnel system, and nothing on record allows it
        job, hr = "wl:batch-runner-01", Perm("app:hr-suite", read)
        times = moments(10, 25)
        for t in times:
            self.event(t, "service-log", job, *hr)
        self.inflated.add(job)
        self.drift_onset[job] = times[0]
        self.plant("unexpected-connection", job, "batch-runner-01 reads the personnel system without any permission on record")
        self._running_copies()

    def _running_copies(self) -> None:
        """Every agent runs as a series of copies, each for about a month. One copy is on nobody's list."""
        r, copies = self.later, defaultdict(list)
        for agent in [n.id for n in self.nodes.values() if n.type in ("ai_agent", "sub_agent")]:
            t, number = START - timedelta(days=r.uniform(1, 25)), 1
            while t < NOW:
                end = t + timedelta(days=r.uniform(20, 40))
                copy = AgentInstance(f"run:{agent.split(':', 1)[1]}-{number:02}", agent, t, end if end < NOW else None,
                                     f"node-{r.randint(1, 6)}")
                copies[agent].append(copy)
                self.instances.append(copy)
                t, number = end, number + 1
        for i, e in enumerate(self.events):
            if e.actor in copies and e.type != "owner.changed":
                self.events[i] = replace(e, instance=next(c.id for c in copies[e.actor] if c.active(e.ts)))
        for n in self.unregistered:
            if n.startswith("agent:"):
                self.events = [replace(e, instance=f"run:{n.split(':', 1)[1]}-01") if e.actor == n else e for e in self.events]
        for day in range(2, 30, 3):
            self.event(NOW - timedelta(days=day, hours=r.uniform(0, 20)), "agent-tool-log", "agent:concierge", "app:wiki",
                       "read", instance="run:concierge-x9")
        self.plant("runtime-mismatch", "agent:concierge", "a copy of concierge that is missing from the inventory")

    def name_scenarios(self) -> None:
        """The answer key by rule for the problems planted earlier."""
        orch, rec, swp = "agent:ops-orchestrator", "agent:reconcile-assistant", "agent:ledger-sweeper"
        ghost, wl = "wl:shadow-exporter", "wl:batch-runner-03"
        for rule, subject, story in [
            ("unregistered-identity", swp, "the forgotten agent"),
            ("undeclared-delegation", swp, "reconcile-assistant issued it a token that nobody declared"),
            ("excessive-delegation", swp, "it may administer payments, which nobody approved"),
            ("excessive-delegation", rec, f"it receives everything that {orch} has"),
            ("unregistered-identity", ghost, "a workload that nobody registered"),
            ("unexpected-connection", ghost, "it reads the analytics lake without any permission on record"),
            ("excessive-delegation", "agent:doc-summariser", "it inherits write access to the personnel system"),
            ("orphaned-account", "svc:legacy-billing", "the application was retired, its account still works"),
            ("unapproved-permission", "ci:mobile-release", "a mobile pipeline can deploy to payments"),
            ("unapproved-permission", "int:courierlink-sync", "a vendor account administers the shipping application"),
            ("unapproved-permission", "agent:campaign-writer", "a marketing agent reads payroll"),
            ("unapproved-permission", "ci:build-08", "a build account administers the secrets hub"),
            ("unapproved-permission", wl, "seven small permissions that nobody approved"),
            ("permission-accumulation", wl, "one more permission every three weeks"),
            ("no-owner", wl, "nobody is accountable"),
            ("expired-credential", "int:supplynet-feed", "its credential is used after its expiry date"),
            ("ungoverned-owner-change", "machine:gateway-2", "a new owner whom nobody approved")]:
            self.plant(rule, subject, story)

    def finish(self) -> tuple[World, GroundTruth]:
        self.events.sort(key=lambda e: (e.ts, e.actor, e.target, e.action))
        kept = [e for e in self.events
                if not (e.target == "app:legacy-billing" and e.ts > RETIRED)]
        events = tuple(replace(e, id=f"ev-{i:05}") for i, e in enumerate(kept, 1))
        world = World(NOW, self.nodes, tuple(self.grants), tuple(self.delegations), tuple(self.credentials),
                      tuple(self.approvals), tuple(self.dependencies), tuple(self.workflows), events)
        plan = plan_projects(world)
        world = replace(world, projects=tuple(p.project for p in plan), instances=tuple(self.instances))
        truth = GroundTruth(frozenset(self.unregistered), frozenset(self.hidden_links),
                            frozenset(self.inflated), self.lineage, self.drift_onset,
                            {p.project.id: p.verdict for p in plan}, {p.project.id: p.problems for p in plan},
                            tuple(self.scenarios))
        return world, truth


def generate(seed: int = 7, trace_loss: float = 0.0, identity_problems: bool = True) -> tuple[World, GroundTruth]:
    """Without `identity_problems` it is the company that the research claims were fixed on. That one must not change."""
    b = Builder(seed, trace_loss)
    b.company()
    b.forgotten_agent()
    b.other_scenarios()
    b.slow_changes()
    b.background_activity()
    b.hidden_callers()
    if identity_problems:
        b.name_scenarios()
        b.identity_problems()
    return b.finish()
