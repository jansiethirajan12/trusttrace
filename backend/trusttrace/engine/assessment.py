"""Puts one change assessment into a self-contained document, for the API and the evidence ledger."""

from __future__ import annotations

import hashlib

from ..domain import Project
from .change import ChangeLab, Impact, Link
from .findings import ASSUMPTIONS
from .gates import Assessment, assess
from .safer import find_safer
from .together import Together

MAX_PATHS = 10


def report(lab: ChangeLab, project: Project) -> dict:
    a = assess(lab, project)
    safer = find_safer(lab, a)
    return {
        "id": "C-" + hashlib.sha256(f"{project.id}|{a.verdict}|{sorted(a.failed)}".encode()).hexdigest()[:8],
        "project": project.id, "name": project.name, "kind": project.kind, "assessed_at": lab.world.now.isoformat(),
        "judged_by": getattr(lab.policy, "name", "built-in rules"),  # rules can change, so a record must name them
        "rules": list(a.failed), **_judgement(a), "impact": _impact(a.impact),
        "safer_version": None if safer is None else {
            "changes": [{"suggestion": t.label, "exposure_saved": t.exposure_saved,
                         "unapproved_authority_saved": t.unapproved_saved, "work_kept": list(t.work_kept)}
                        for t in safer.tweaks],
            **_judgement(safer.assessment), "added_exposure": safer.assessment.impact.added},
        "assumptions": [*ASSUMPTIONS, "The plan is complete: whatever it does not mention cannot be assessed.",
                        "A document counts as provided when the plan names it. Its content is not checked."],
    }


def together_report(t: Together) -> dict:
    return {
        "projects": [{"id": a.project.id, "name": a.project.name, "verdict": a.verdict, "added_exposure": a.impact.added,
                      "removed_exposure": a.impact.removed} for a in t.alone],
        **_judgement(t.joint), "added_exposure": t.joint.impact.added, "removed_exposure": t.joint.impact.removed,
        "only_together": [{"kind": x.kind, "subject": x.subject, "detail": x.detail, "needs": list(x.projects),
                           "route": list(x.route)} for x in t.interactions],
        "assumptions": [*ASSUMPTIONS, "All chosen projects are live at the same time. The order of their go-live dates is not "
                        "examined."]}


def _judgement(a: Assessment) -> dict:
    return {"verdict": a.verdict,
            "gates": [{"id": g.id, "title": g.title, "status": g.status, "reasons": list(g.reasons)} for g in a.gates],
            "required_evidence": [{"kind": e.kind, "about": e.about, "status": e.status, "why": e.why}
                                  for e in a.evidence]}


def _impact(i: Impact) -> dict:
    def links(items: tuple[Link, ...]) -> list[dict]:
        return [{"source": x.source, "target": x.target, "kind": x.kind, "detail": x.detail} for x in items]

    return {
        "new_identities": list(i.new_identities), "new_systems": list(i.new_systems),
        "new_trust_relationships": links(i.links), "new_privilege_dependencies": links(i.control),
        "existing_items_named": list(i.touched), "existing_systems_newly_reachable": list(i.exposed),
        "unapproved_authority": [{"identity": u.identity, "permission": str(u.perm), "weight": u.weight,
                                  "chain": list(u.chain)} for u in i.unapproved],
        "added_exposure": i.added, "removed_exposure": i.removed, "path_counts_are_minimum": i.paths_are_minimum,
        "reach": [{"identity": r.identity, "is_new": r.is_new, "before": r.before, "after": r.after,
                   "new_targets": list(r.new_targets), "relies_on": list(r.relies_on), "new_path_count": len(r.new_paths),
                   "new_paths": [{"nodes": p.nodes, "rules": list(p.rules)} for p in r.new_paths[:MAX_PATHS]]}
                  for r in i.reach],
        "disruption": {"work_that_stops": [{"name": w.name, "documented": w.documented} for w in i.broken],
                       "planned_but_impossible": list(i.unworkable)},
    }
