"""PRE-DEPLOYMENT TRUST ASSESSMENT: security gates and the evidence a change must bring.

Each gate is one readable rule with a reason attached, and there is no overall score to hide behind.
The verdict is advice. A person decides, and nothing here deploys or blocks anything.

The rules can also come from an OPA policy server (see trusttrace/policy/opa.py and policies/gates.rego).
"""

from __future__ import annotations

from dataclasses import dataclass

from ..domain import Project
from .change import ChangeLab, Impact

READY, NEEDS_EVIDENCE, NOT_READY = "ready", "evidence needed", "not ready"
PASS, FAIL, WAITING, NOT_APPLICABLE = "pass", "fail", "evidence missing", "not applicable"
POWERFUL = ("admin", "deploy")

GATES = {
    "ownership": "Every new identity has an owner and a purpose",
    "approval": "Every permission the change creates was approved, inherited ones included",
    "existing-reach": "No existing identity gains a route to something sensitive",
    "vendor": "No vendor account can reach something sensitive, and new vendors were reviewed",
    "continuity": "Existing work keeps running, and the planned work can actually run",
    "powerful-access": "New admin and deploy permissions were reviewed",
    "data-protection": "New stores of sensitive data have a protection plan",
    "fallback": "Critical services have a fallback for what they newly depend on",
}
# Gates that a document can satisfy. The others look at facts, which no document can change
DOCUMENTS = {"vendor-review": "vendor", "access-review": "powerful-access", "protection-plan": "data-protection",
             "fallback-plan": "fallback"}


@dataclass(frozen=True)
class Evidence:
    kind: str
    about: str
    status: str  # provided or missing
    why: str


@dataclass(frozen=True)
class Gate:
    id: str
    title: str
    status: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Assessment:
    project: Project
    impact: Impact
    gates: tuple[Gate, ...]
    evidence: tuple[Evidence, ...]

    @property
    def verdict(self) -> str:
        states = {g.status for g in self.gates}
        return NOT_READY if FAIL in states else NEEDS_EVIDENCE if WAITING in states else READY

    @property
    def failed(self) -> tuple[str, ...]:
        return tuple(g.id for g in self.gates if g.status == FAIL)


def assess(lab: ChangeLab, project: Project) -> Assessment:
    """The engine finds the facts; the policy decides what they mean. Which policy that is depends on the set-up."""
    impact = lab.impact(project.change)
    evidence = _evidence(lab, project, impact)
    decide = lab.policy or built_in_policy
    return Assessment(project, impact, tuple(decide(_facts(lab, project, impact, evidence))), evidence)


def built_in_policy(facts: dict) -> list[Gate]:
    """The same rules as policies/gates.rego, for use without a policy server. A test compares the two."""
    gates = []
    for id, title in GATES.items():
        failed = facts["problems"].get(id, [])
        waiting = [f"{e['about']}: {e['why']}" for kind, gate in DOCUMENTS.items() if gate == id
                   for e in facts["evidence"] if e["kind"] == kind and e["status"] == "missing"]
        status = FAIL if failed else WAITING if waiting else PASS if facts["applies"].get(id, True) else NOT_APPLICABLE
        gates.append(Gate(id, title, status, tuple(failed + waiting)))
    return gates


def _facts(lab: ChangeLab, project: Project, impact: Impact, evidence: tuple[Evidence, ...]) -> dict:
    """Everything a policy may judge, as plain JSON values. It contains no verdict."""
    nodes = {**lab.world.nodes, **{n.id: n for n in project.change.nodes}}

    def reaches(r) -> str:
        weak = f", because {' and '.join(r.relies_on)} without approval" if r.relies_on else ""
        targets = ", ".join(r.new_targets) or "nothing"
        return f"{r.identity} exposure {r.before:g} -> {r.after:g}, newly reaching {targets}{weak}"

    # Not `rise`: a plan that takes one sensitive target away and opens another one has opened something
    risen = [r for r in impact.reach if r.gained > 0]
    asked = {e.kind for e in evidence}
    problems = {
        "ownership": [f"{e.about}: {e.why}" for kind in ("owner", "purpose") for e in evidence
                      if e.kind == kind and e.status == "missing"],
        "approval": [f"{u.identity} gets {u.perm}" + (f" from {u.chain[-2]}" if len(u.chain) > 1 else "")
                     for u in impact.unapproved],
        "existing-reach": [reaches(r) for r in risen if not r.is_new],
        "vendor": [reaches(r) for r in risen if nodes[r.identity].vendor],
        "continuity": [f"would stop: {w.name}" for w in impact.broken]
                      + [f"planned but impossible: {name}" for name in impact.unworkable],
    }
    return {
        "project": {"id": project.id, "kind": project.kind},
        "problems": problems,
        "applies": {
            "ownership": bool(impact.new_identities),
            "approval": bool(project.change.grants or project.change.delegations),
            "vendor": "vendor-review" in asked or bool(problems["vendor"]),
            "powerful-access": "access-review" in asked, "data-protection": "protection-plan" in asked,
            "fallback": "fallback-plan" in asked,
        },
        "evidence": [{"kind": e.kind, "about": e.about, "status": e.status, "why": e.why} for e in evidence],
        "impact": {
            "added_exposure": impact.added, "removed_exposure": impact.removed,
            "reach": [{"identity": r.identity, "is_new": r.is_new, "vendor": nodes[r.identity].vendor,
                       "before": r.before, "after": r.after, "new_targets": list(r.new_targets)} for r in impact.reach]},
    }


def _evidence(lab: ChangeLab, project: Project, impact: Impact) -> tuple[Evidence, ...]:
    """Everything the project should be able to show. For documents we can see that one was named, not whether it is good."""
    change, out = project.change, []

    def need(kind: str, about: str, why: str, present: bool | None = None) -> None:
        there = (kind, about) in project.evidence if present is None else present
        item = Evidence(kind, about, "provided" if there else "missing", why)
        if item not in out:
            out.append(item)

    for n in change.nodes:
        if n.is_identity and n.type != "human":
            need("owner", n.id, "somebody must be accountable for it", n.owner is not None)
            need("purpose", n.id, "nobody can judge its permissions without knowing what it is for", bool(n.purpose))
        if n.type == "vendor":
            need("vendor-review", n.id, "a vendor's weakness becomes ours")
        if n.data_class in ("confidential", "restricted"):
            need("protection-plan", n.id, f"it will hold {n.data_class} data")
    lacking = {(u.identity, u.perm) for u in impact.unapproved}
    for g in change.grants:
        need("approval", f"{g.principal} {g.perm}", "every permission needs a named approval",
             (g.principal, g.perm) not in lacking)
        if g.perm.action in POWERFUL:
            need("access-review", f"{g.principal} {g.perm}", "it is powerful: say why it is needed and when it ends")
    for u in impact.unapproved:
        if len(u.chain) > 1:
            need("approval", f"{u.identity} {u.perm}", f"inherited from {u.chain[-2]}", False)
    nodes = {**lab.world.nodes, **{n.id: n for n in change.nodes}}
    for d in change.dependencies:
        source = nodes[d.source]
        if source.type == "business_service" and source.criticality >= lab.cfg.critical_service_level:
            need("fallback-plan", d.source, f"it will stop if {d.target} stops")
    return tuple(out)
