"""Security Change Lab: assess the stored projects, or a plan of your own. Assessing never stores or applies a plan."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..db.records import append_to_ledger, audit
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
)
from ..engine.assessment import report, together_report
from ..engine.change import ChangeError
from ..engine.gates import assess
from ..engine.together import assess_together
from .analysis import Analysis, current
from .guard import Recorder, Simulator, Viewer
from .lab import WARNING
from .people import Body

router = APIRouter(tags=["change lab"])
Now = Annotated[Analysis, Depends(current)]
Action = Literal["read", "write", "deploy", "admin"]
MAX_ITEMS = 50  # keeps one request from occupying the server for long


class ProjectRow(BaseModel):
    id: str
    name: str
    kind: str
    owner: str
    summary: str
    go_live: datetime
    verdict: str
    failed_gates: list[str]


class NewItem(Body):
    id: str = Field(max_length=100, examples=["svc:new-tool"])
    type: Literal["ai_agent", "sub_agent", "service_account", "cloud_workload", "application", "data_asset", "vendor"]
    owner: str | None = None
    purpose: str = Field("", max_length=500)
    criticality: int = Field(1, ge=1, le=5)
    data_class: Literal["internal", "confidential", "restricted"] | None = None
    runs_as: str | None = None
    vendor: str | None = None


class Permission(Body):
    resource: str
    action: Action

    def perm(self) -> Perm:
        return Perm(self.resource, self.action)


class NewPermission(Permission):
    identity: str


class NewDelegation(Body):
    parent: str
    child: str
    mode: Literal["passthrough", "scoped"] = "scoped"
    scope: list[Permission] = Field(default=[], max_length=MAX_ITEMS)


class NewApproval(Body):
    identity: str
    approver: str = Field(max_length=100)
    scope: list[Permission] = Field(min_length=1, max_length=MAX_ITEMS)


class NewCredential(Body):
    identity: str
    stored_in: str | None = None


class NewDependency(Body):
    source: str
    target: str


class PlannedWork(Body):
    name: str = Field(max_length=200)
    service: str
    needs: list[NewPermission] = Field(max_length=MAX_ITEMS)


class Document(Body):
    kind: Literal["vendor-review", "access-review", "protection-plan", "fallback-plan"]
    about: str


class Plan(Body):
    """Only list what is new or removed. Approvals are separate from permissions: a permission without one is flagged."""

    name: str = Field(min_length=1, max_length=200)
    kind: Literal["application", "integration", "ai-agent", "cloud-migration", "permission-change"]
    items: list[NewItem] = Field(default=[], max_length=MAX_ITEMS)
    permissions: list[NewPermission] = Field(default=[], max_length=MAX_ITEMS)
    delegations: list[NewDelegation] = Field(default=[], max_length=MAX_ITEMS)
    approvals: list[NewApproval] = Field(default=[], max_length=MAX_ITEMS)
    credentials: list[NewCredential] = Field(default=[], max_length=MAX_ITEMS)
    dependencies: list[NewDependency] = Field(default=[], max_length=MAX_ITEMS)
    work: list[PlannedWork] = Field(default=[], max_length=MAX_ITEMS)
    removes: list[str] = Field(default=[], max_length=MAX_ITEMS, description="ids of existing permissions, "
                               "delegations or credentials")
    evidence: list[Document] = Field(default=[], max_length=MAX_ITEMS)

    def project(self, now: datetime, author: str) -> Project:
        def scope(permissions: list[Permission]) -> frozenset[Perm]:
            return frozenset(p.perm() for p in permissions)

        return Project("prj-draft", self.name, self.kind, author, "", now, Change(
            nodes=tuple(Node(i.id, i.type, i.id.split(":", 1)[-1], now, i.owner, i.purpose, criticality=i.criticality,
                             data_class=i.data_class, runs_as=i.runs_as, vendor=i.vendor) for i in self.items),
            grants=tuple(Grant(f"plan-grant-{n}", p.identity, p.perm(), now) for n, p in enumerate(self.permissions, 1)),
            delegations=tuple(Delegation(f"plan-dlg-{n}", d.parent, d.child, d.mode, now, scope(d.scope))
                              for n, d in enumerate(self.delegations, 1)),
            credentials=tuple(Credential(f"plan-cred-{n}", c.identity, now, stored_in=c.stored_in)
                              for n, c in enumerate(self.credentials, 1)),
            approvals=tuple(Approval(f"plan-appr-{n}", a.identity, a.approver, scope(a.scope), now)
                            for n, a in enumerate(self.approvals, 1)),
            dependencies=tuple(Dependency(d.source, d.target, now) for d in self.dependencies),
            workflows=tuple(Workflow(f"plan-wf-{n}", w.name, w.service, tuple(Step(p.identity, p.perm()) for p in w.needs))
                            for n, w in enumerate(self.work, 1)),
            removes=frozenset(self.removes)), frozenset((e.kind, e.about) for e in self.evidence))


class Chosen(Body):
    projects: list[str] = Field(min_length=2, max_length=10)


def _find(a: Analysis, id: str) -> Project:
    project = next((p for p in a.world.projects if p.id == id), None)
    if project is None:
        raise HTTPException(404, f"no project called {id}")
    return project


@router.get("/projects")
def projects(_: Viewer, a: Now) -> list[ProjectRow]:
    """The planned projects, each with its verdict."""
    judged = [(p, assess(a.changes, p)) for p in a.world.projects]
    return [ProjectRow(id=p.id, name=p.name, kind=p.kind, owner=p.owner, summary=p.summary, go_live=p.go_live,
                       verdict=x.verdict, failed_gates=list(x.failed)) for p, x in judged]


@router.get("/projects/{id}/assessment")
def assessment(id: str, _: Viewer, a: Now) -> dict:
    """The pre-deployment trust assessment: what changes, which gates fail, what evidence is missing, what is safer."""
    return {"warning": WARNING, **report(a.changes, _find(a, id))}


@router.post("/projects/{id}/assessment", status_code=201)
def record_assessment(id: str, request: Request, account: Recorder, a: Now) -> dict:
    """Recalculates the assessment and records it in the evidence ledger."""
    result = report(a.changes, _find(a, id))
    with request.app.state.db.begin() as conn:
        entry = append_to_ledger(conn, a.seal(result, account.username))
        audit(conn, account.username, "assessment.recorded", id, seq=entry.seq, verdict=result["verdict"])
    return {"seq": entry.seq, "hash": entry.hash, "finding": result}


@router.post("/simulations/change", tags=["simulation"])
def assess_plan(body: Plan, request: Request, account: Simulator, a: Now) -> dict:
    """Assess your own plan. It is not stored."""
    try:
        result = report(a.changes, body.project(a.world.now, account.username))
    except ChangeError as e:
        raise HTTPException(422, str(e)) from None
    with request.app.state.db.begin() as conn:
        audit(conn, account.username, "simulation.change", body.name, verdict=result["verdict"])
    return {"warning": WARNING, **result}


@router.post("/simulations/projects-together", tags=["simulation"])
def assess_several(body: Chosen, request: Request, account: Simulator, a: Now) -> dict:
    """What would happen if all of these planned projects went live, and what does no single assessment show?"""
    chosen = [_find(a, id) for id in body.projects]
    try:
        result = together_report(assess_together(a.changes, chosen))
    except ChangeError as e:
        raise HTTPException(422, str(e)) from None
    with request.app.state.db.begin() as conn:
        audit(conn, account.username, "simulation.projects-together", ", ".join(body.projects), verdict=result["verdict"])
    return {"warning": WARNING, **result}
