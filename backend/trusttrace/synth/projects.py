"""Seven planned projects with their answer key. The verdicts were decided by design, before any engine existed to judge them.

    cloud-settlement   scenario 6: a cloud migration with several hidden consequences
    refund-agent       an AI agent that inherits far more than it was approved for
    yard-planner       a sound application whose paperwork is incomplete
    parcel-tracking    a careful vendor integration; must NOT be flagged
    pipeline-cleanup   removes a dangerous permission; must NOT be flagged
    message-cleanup    sound on its own
    pay-messages       sound on its own. Together with message-cleanup it opens a route to the payroll
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from ..domain import (
    Approval,
    Change,
    Credential,
    Delegation,
    Dependency,
    Grant,
    Node,
    Perm,
    Project,
    Step,
    Workflow,
    World,
)

MARA = "human:mara-lindqvist"


@dataclass(frozen=True)
class Planned:
    project: Project
    verdict: str
    problems: frozenset[str] = frozenset()


class _Draft:
    def __init__(self, world: World, key: str):
        self.now, self.key = world.now, key
        self.nodes, self.grants, self.approvals = [], [], []

    def node(self, id: str, type: str, owner: str | None = MARA, **kw) -> None:
        self.nodes.append(Node(id, type, id.split(":", 1)[1], self.now, owner=owner, **kw))

    def grant(self, who: str, resource: str, action: str, approved: bool = True) -> None:
        perm = Perm(resource, action)
        self.grants.append(Grant(f"plan-{self.key}-grant-{len(self.grants) + 1}", who, perm, self.now))
        if approved:
            self.approve(who, perm)

    def approve(self, who: str, *perms: Perm) -> None:
        self.approvals.append(Approval(f"plan-{self.key}-appr-{len(self.approvals) + 1}", who, "human:security-board",
                                       frozenset(perms), self.now))

    def project(self, name: str, kind: str, summary: str, days: int, evidence=(), **parts) -> Project:
        change = Change(tuple(self.nodes), tuple(self.grants), approvals=tuple(self.approvals), **parts)
        return Project(f"prj-{self.key}", name, kind, MARA, summary, self.now + timedelta(days=days), change,
                       frozenset(evidence))


def _existing_grant(world: World, who: str, resource: str, action: str) -> str:
    return next(g.id for g in world.grants if g.principal == who and g.perm == Perm(resource, action))


def plan_projects(world: World) -> list[Planned]:
    return [_cloud_settlement(world), _refund_agent(world), _yard_planner(world), _parcel_tracking(world),
            _pipeline_cleanup(world), _message_cleanup(world), _pay_messages(world)]


# Which of them are dangerous only as a pair, who gains what, and by which design
ONLY_TOGETHER = (frozenset({"prj-message-cleanup", "prj-pay-messages"}), "ci:build-05", "data:payroll")


def _cloud_settlement(world: World) -> Planned:
    d = _Draft(world, "cloud-settlement")
    app, runner, sync, vendor = "app:settlement-cloud", "wl:settlement-cloud", "wl:settlement-sync", "int:skyharbor-deploy"
    replica, hub = "data:settlement-replica", "app:secrets-hub"
    d.node("vendor:skyharbor", "vendor", None)
    d.node(replica, "data_asset", None, data_class="confidential", criticality=3)
    d.node(runner, "cloud_workload", purpose="runs settlement-cloud", monitored=0.5)
    d.node(app, "application", criticality=5, runs_as=runner)
    d.node(sync, "cloud_workload", None, purpose="copies the ledger to the cloud", monitored=0.3)  # nobody owns it
    d.node(vendor, "service_account", purpose="skyharbor deployment", monitored=0.4, vendor="vendor:skyharbor")
    d.node("svc:migration-runner", "service_account", purpose="moves secrets during the migration", monitored=0.5)
    d.grant(runner, replica, "read")
    d.grant(sync, "data:settlement-ledger", "read")
    d.grant(sync, replica, "write")
    d.grant(vendor, app, "deploy")
    d.grant("svc:migration-runner", hub, "read")
    d.grant("svc:migration-runner", hub, "admin", approved=False)  # "temporary", never approved, no end date
    # Storing the vendor's secret in the secrets hub looks like good practice, but ci:build-08 already administers it
    credentials = (Credential("cred:skyharbor-deploy", vendor, world.now, stored_in=hub),
                   Credential("cred:migration-runner", "svc:migration-runner", world.now))
    service = "service:daily-settlement"
    return Planned(d.project(
        "Move settlement to the cloud", "cloud-migration",
        "Run a copy of the settlement engine at a cloud vendor and switch the daily settlement over to it.", 45,
        credentials=credentials,
        dependencies=(Dependency(service, app, world.now), Dependency(app, replica, world.now),
                      Dependency(app, hub, world.now)),
        workflows=(Workflow("plan-wf-cloud-run", "Cloud settlement run", service, (Step(runner, Perm(replica, "read")),)),
                   Workflow("plan-wf-cloud-release", "Cloud release", service, (Step(vendor, Perm(app, "deploy")),)),
                   Workflow("plan-wf-cloud-copy", "Ledger copy", service, (
                       Step(sync, Perm("data:settlement-ledger", "read")), Step(sync, Perm(replica, "write")))),
                   Workflow("plan-wf-secrets", "Read migration secrets", service, (
                       Step("svc:migration-runner", Perm(hub, "read")),))),
        # The plan switches off access to the old system. The daily settlement check still needs it
        removes=frozenset({_existing_grant(world, "agent:ops-orchestrator", "app:settlement-engine", "read")})),
        "not ready", frozenset({"ownership", "approval", "existing-reach", "vendor", "continuity"}))


def _refund_agent(world: World) -> Planned:
    d, agent, parent = _Draft(world, "refund-agent"), "agent:refund-assistant", "agent:ops-orchestrator"
    pay = Perm("app:payments-core", "read")
    d.node(agent, "sub_agent", purpose="prepares refund proposals", monitored=0.5)
    d.grant(agent, "app:claims-portal", "read")
    d.approve(agent, pay)
    return Planned(d.project(
        "Refund assistant", "ai-agent", "A new sub-agent reads claims and payments and drafts refunds for a person.", 20,
        # "passthrough" was the quickest setting. It hands over everything the parent holds, payment admin included
        delegations=(Delegation("plan-refund-agent-dlg-1", parent, agent, "passthrough", world.now),),
        workflows=(Workflow("plan-wf-refund", "Draft refunds", "service:claims-handling", (
            Step(agent, Perm("app:claims-portal", "read")), Step(agent, pay))),)),
        "not ready", frozenset({"approval"}))


def _yard_planner(world: World) -> Planned:
    d, app, svc, ci = _Draft(world, "yard-planner"), "app:yard-planner", "svc:yard-planner", "ci:yard-release"
    d.node(svc, "service_account", purpose="runs yard-planner", monitored=0.8)
    d.node(app, "application", criticality=2, runs_as=svc)
    d.node(ci, "service_account", purpose="deploys yard-planner", monitored=0.7)
    d.grant(svc, "data:shipment-records", "read")
    d.grant(ci, app, "deploy")  # approved, but nobody documented the review of this powerful permission
    return Planned(d.project(
        "Yard planner", "application", "A small tool that plans which truck uses which gate.", 30,
        credentials=(Credential("cred:yard-planner", svc, world.now),
                     Credential("cred:yard-release", ci, world.now, stored_in="app:ci-forge")),
        dependencies=(Dependency(app, "data:shipment-records", world.now),),
        workflows=(Workflow("plan-wf-yard", "Plan the yard", "service:freight-delivery", (
            Step(svc, Perm("data:shipment-records", "read")), Step(ci, Perm(app, "deploy")))),)),
        "evidence needed")


def _parcel_tracking(world: World) -> Planned:
    d, integration = _Draft(world, "parcel-tracking"), "int:parceleye-read"
    d.node("vendor:parceleye", "vendor", None)
    d.node(integration, "service_account", purpose="shows parcel status in the shop", monitored=0.9,
           vendor="vendor:parceleye")
    d.grant(integration, "app:web-store", "read")
    return Planned(d.project(
        "Parcel tracking", "integration", "A vendor shows parcel status in the web store, read-only.", 14,
        evidence=[("vendor-review", "vendor:parceleye")],
        credentials=(Credential("cred:parceleye-read", integration, world.now),),
        workflows=(Workflow("plan-wf-parcel", "Show parcel status", "service:online-store", (
            Step(integration, Perm("app:web-store", "read")),)),)), "ready")


def _pipeline_cleanup(world: World) -> Planned:
    return Planned(_Draft(world, "pipeline-cleanup").project(
        "Pipeline clean-up", "permission-change", "Take away the mobile pipeline's right to deploy to payments.", 7,
        removes=frozenset({_existing_grant(world, "ci:mobile-release", "app:payments-core", "deploy")})), "ready")


def _message_cleanup(world: World) -> Planned:
    """Nothing sensitive is behind the message gateway today, so administering it is harmless."""
    d, pipeline, app = _Draft(world, "message-cleanup"), "ci:build-05", "app:notify-gateway"
    d.grant(pipeline, app, "admin")
    return Planned(d.project(
        "Automatic message clean-up", "permission-change",
        "A pipeline may delete old messages by itself, which needs admin rights on the message gateway.", 21,
        evidence=[("access-review", f"{pipeline} {app}#admin")],
        workflows=(Workflow("plan-wf-cleanup", "Delete old messages", "service:marketing", (
            Step(pipeline, Perm(app, "admin")),)),)), "ready")


def _pay_messages(world: World) -> Planned:
    """Nobody administers the message gateway today, so nobody can take the new secret from it."""
    d, svc = _Draft(world, "pay-messages"), "svc:pay-messages"
    d.node(svc, "service_account", purpose="tells people when their payslip is ready", monitored=0.7)
    d.grant(svc, "data:payroll", "read")
    return Planned(d.project(
        "Payslip messages", "application", "The message gateway tells people every month that their payslip is ready.", 28,
        credentials=(Credential("cred:pay-messages", svc, world.now, stored_in="app:notify-gateway"),),
        workflows=(Workflow("plan-wf-pay", "Announce payslips", "service:workforce", (
            Step(svc, Perm("data:payroll", "read")),)),)), "ready")
