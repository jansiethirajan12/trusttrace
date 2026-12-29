"""Turns engine output into one finding that carries its own evidence."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable

from ..config import Config
from ..domain import World
from .authority import authority_inflation, effective_authority, trace_lineage
from .debt import build_debt
from .detections import detect
from .discovery import Discovery
from .drift import collect_signals, score_at
from .history import timeline
from .remediation import ContainmentLab, Outcome

ASSUMPTIONS = [
    "Logs are complete and genuine.",
    "The attacker has full control of the identity.",
    "Reachable means the permissions allow it; no exploit has been tested.",
    "A stored secret whose end date has passed is a way in only if the logs show that it was still accepted.",
    "A token derived from another identity stops working when that identity loses the permission.",
]


def outcome_summary(o: Outcome) -> dict:
    return {
        "action": o.label, "exposure_before": o.exposure_before, "exposure_after": o.exposure_after,
        "reduction": round(o.reduction, 3), "paths_before": o.paths_before, "paths_after": o.paths_after,
        "now_safe": list(o.now_safe), "still_exposed": list(o.still_exposed),
        "work_broken": [w.name for w in o.broken],
        "services_disrupted": list(o.services), "work_slowed": [w.name for w in o.slowed],
        "breaks_nothing_known": o.safe, "note": o.note, "counts_are_minimum": o.counts_are_minimum,
    }


def business_impact(world: World, targets: Iterable[str], downstream: Iterable[tuple[str, int]]) -> dict:
    """What a takeover would mean for the business, in its own terms: services, kinds of data, and who depends on them."""
    reached = [world.nodes[t] for t in sorted(targets)]
    return {"services_disrupted": [{"id": n.id, "criticality": n.criticality} for n in reached if n.type == "business_service"],
            "data_exposed": [{"id": n.id, "data_class": n.data_class} for n in reached if n.data_class],
            "would_feel_it": [{"id": id, "steps": steps} for id, steps in downstream if id not in targets]}


def investigate(discovery: Discovery, identity: str, cfg: Config | None = None) -> dict:
    """One complete, self-contained finding. Observed, inferred and simulated content stay in separate sections."""
    cfg = cfg or Config()
    world: World = discovery.world
    authority = effective_authority(world)
    inflation = authority_inflation(world, identity, authority, cfg)
    lab = ContainmentLab(world, identity, cfg)
    best = lab.recommend()
    issues = [d for d in detect(discovery, cfg, authority) if d.subject == identity]
    links = [r for r in discovery.hidden if identity in (r.source, r.target)]
    lineage = [trace_lineage(world, identity, p, authority) for p, _ in inflation.excess]
    signals = collect_signals(discovery, cfg)
    mine = signals.get(identity, [])
    drift = score_at(mine, world.now, cfg)
    debt = build_debt(discovery, signals, cfg)
    rules = sorted({i.rule for i in issues}) + (["authority-inflation"] if inflation.excess else [])

    def relationship(r) -> dict:
        return {"from": r.source, "to": r.target, "kind": r.kind, "confidence": r.confidence,
                "first_seen": r.first_seen.isoformat(), "last_seen": r.last_seen.isoformat(),
                "explanation": r.explanation, "evidence": list(r.evidence)}

    return {
        "id": "F-" + hashlib.sha256(f"{identity}|{sorted(rules)}".encode()).hexdigest()[:8],
        "identity": identity,
        "rules": rules,
        "assessed_at": world.now.isoformat(),
        "observed": {
            "issues": [{
                "rule": i.rule, "detail": i.detail, "evidence": list(i.evidence), "severity": i.severity,
                "confidence": i.confidence, "why": i.why, "affected": list(i.affected)} for i in issues],
            "relationships": [relationship(r) for r in links if r.status == "observed"],
            "lineage": [{"permission": str(x.perm), "chain": list(x.chain), "approval_lost_at": x.approval_lost_at,
                         "times_used": x.times_used, "evidence": list(x.evidence)} for x in lineage],
        },
        "inferred": {"relationships": [relationship(r) for r in links if r.status == "inferred"]},
        "calculated": {"authority_inflation": round(inflation.share, 3),
                       "contributions": [{"permission": str(p), "weight": w} for p, w in inflation.excess],
                       "drift": {"score": drift.score, "by_dimension": drift.parts, "timeline": [
                           {"date": s.start.isoformat(), "resolved": s.solved.isoformat() if s.solved else None,
                            "dimension": s.dimension, "rule": s.kind, "detail": s.detail,
                            "confidence": s.confidence, "evidence": list(s.evidence)} for s in timeline(mine)]},
                       "trust_debt": debt.of(identity, world.now)},
        "simulated": {
            "targets": lab.before.targets,
            "paths": [{"nodes": p.nodes, "rules": list(p.rules)} for p in lab.before.paths[:20]],
            "path_count": len(lab.before.paths), "path_count_is_minimum": lab.before.truncated,
            "business_impact": business_impact(world, lab.before.targets, lab.before.downstream),
            "recommendation": outcome_summary(best) if best else None,
        },
        "assumptions": ASSUMPTIONS,
    }
