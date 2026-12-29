"""Measures one company. Every function returns plain numbers; None means "there was nothing to measure"."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from ..config import Config
from ..engine.attack import rehearse
from ..engine.authority import effective_authority
from ..engine.discovery import discover
from ..engine.findings import investigate
from ..engine.remediation import ContainmentLab, Fix
from ..synth.generator import START
from .approaches import ALL, Static
from .datasets import Case, as_of
from .oracle import reachable_targets
from .protocol import REVIEW_DAYS

Rows = dict[str, dict[str, float | None]]  # approach -> measure -> value


def _share(part: float, whole: float) -> float | None:
    return part / whole if whole else None


def _found(answer: set, truth: set | frozenset) -> tuple[float | None, float | None]:
    """(precision, recall)"""
    return _share(len(answer & truth), len(answer)), _share(len(answer & truth), len(truth))


def _everyone(case: Case) -> set[str]:
    return {n.id for n in case.reality.nodes.values() if n.is_identity} | {e.actor for e in case.reality.events}


def healthy(case: Case) -> set[str]:
    """Identities that never left their approved state. An alert about one of these is a false alarm."""
    return _everyone(case) - case.truth.drift_onset.keys()


def discovery_and_authority(case: Case, cfg: Config) -> Rows:
    rows: Rows = {}
    clean = _everyone(case) - case.truth.inflated
    for make in ALL:
        a = make(case.seen, cfg)
        link_p, link_r = _found(a.links(), case.truth.hidden_links)
        inflated = a.inflated()
        inf_p, inf_r = _found(inflated, case.truth.inflated)
        right = sum(a.lineage(who, perm) == chain for (who, perm), chain in case.truth.lineage.items())
        rows[a.name] = {
            "links_precision": link_p, "links_recall": link_r, "inflation_precision": inf_p, "inflation_recall": inf_r,
            "inflation_false_positive_rate": _share(len(inflated & clean), len(clean)),
            "lineage_accuracy": _share(right, len(case.truth.lineage))}
    return rows


def reach_coverage(case: Case, cfg: Config) -> Rows:
    """Sensitive targets found, for every identity with a planted problem. Judged by the separately written oracle."""
    full = discover(case.reality, cfg).world
    truth = {who: reachable_targets(full, who) for who in sorted(case.truth.drift_onset)}
    total = sum(map(len, truth.values()))
    rows: Rows = {}
    for make in ALL:
        a = make(case.seen, cfg)
        known = a.world.nodes.keys() | {e.actor for e in case.seen.events}
        answers = {who: a.reach(who) if who in known else set() for who in truth}
        said = sum(map(len, answers.values()))
        right = sum(len(answers[who] & truth[who]) for who in truth)
        rows[a.name] = {"targets_found": _share(right, total), "targets_correct": _share(right, said)}
    return rows


def weekly_scores(case: Case, cfg: Config) -> dict[str, dict[str, list[tuple[datetime, float]]]]:
    """approach -> identity -> its score on each review day. Each review sees only what was recorded by that day."""
    out: dict = {make.name: defaultdict(list) for make in ALL}
    day = START + timedelta(days=REVIEW_DAYS)
    while day <= case.seen.now:
        world = as_of(case.seen, day)
        for make in ALL:
            for who, score in make(world, cfg).scores().items():
                out[make.name][who].append((day, score))
        day += timedelta(days=REVIEW_DAYS)
    return out


def _first_alerts(scores: dict[str, list[tuple[datetime, float]]], line: float) -> dict[str, datetime]:
    return {who: day for who, points in scores.items() if (day := next((d for d, s in points if s >= line), None))}


def alert_quality(case: Case, scores: dict, lines: dict[str, float]) -> Rows:
    """Delay runs from the first deviation (or the start of the logs) to the first alert. No alert counts until the end."""
    onset = case.truth.drift_onset
    fine = healthy(case)

    def delay(who: str, alerts: dict[str, datetime]) -> float:
        begin = max(onset[who], START)
        return (max(alerts.get(who, case.seen.now), begin) - begin) / timedelta(days=1)

    rows: Rows = {}
    for name, line in lines.items():
        alerts = _first_alerts(scores[name.removesuffix("-shipped")], line)
        new = [w for w in onset if onset[w] > START]
        slow = sorted(case.gradual)
        rows[name] = {
            "alerts_recall": _share(len(alerts.keys() & onset.keys()), len(onset)),
            "false_alarm_rate": _share(len(alerts.keys() & fine), len(fine)),
            "delay_days": _share(sum(delay(w, alerts) for w in new), len(new)),
            "gradual_delay_days": _share(sum(delay(w, alerts) for w in slow), len(slow))}
    return rows


def containment(case: Case, cfg: Config) -> Rows:
    """Three ways to react, chosen from the records an approach can see, then judged on the complete company."""
    full = discover(case.reality, cfg).world
    seen = discover(case.seen, cfg).world
    visible, rules = effective_authority(seen), Static(case.seen, cfg)
    sums: dict[str, dict[str, float]] = {k: defaultdict(float) for k in ("disable", "revoke-unapproved", "recommended")}
    judged = 0
    for who in sorted(case.truth.inflated):
        lab = ContainmentLab(full, who, cfg)
        if not lab.before.exposure:
            continue
        judged += 1
        best = ContainmentLab(seen, who, cfg).recommend() if who in visible else None
        plans = {"disable": [Fix("disable-identity", who)],
                 "revoke-unapproved": [Fix("revoke-permission", who, p) for p in sorted(rules.excess(who))],
                 "recommended": list(best.fixes) if best else []}
        for name, fixes in plans.items():
            o = lab.test(*fixes)
            sums[name]["reduction"] += o.reduction
            sums[name]["work_stopped"] += len(o.broken)
            sums[name]["disruption"] += o.disruption
            sums[name]["stops_nothing"] += o.safe
            sums[name]["fixed"] += o.reduction >= cfg.minimum_reduction
    return {name: {k: _share(s[k], judged) for k in ("reduction", "work_stopped", "disruption", "stops_nothing", "fixed")}
            for name, s in sums.items()}


def traceability(case: Case, cfg: Config) -> dict[str, float | None]:
    """Can every statement in every finding be followed to a stored record that mentions what the statement is about?"""
    found = discover(case.seen, cfg)
    w = found.world
    records = {r.id: r for group in (w.events, w.grants, w.delegations, w.approvals, w.credentials) for r in group}
    total = resolves = about = truncated = rehearsed = 0
    for who in sorted(case.truth.drift_onset):
        if who not in w.nodes:
            continue
        f = investigate(found, who, cfg)
        statements = [(s["evidence"], {who}) for s in (
            *f["observed"]["issues"], *f["observed"]["lineage"], *f["calculated"]["drift"]["timeline"])]
        statements += [(s["evidence"], {s["from"], s["to"]}) for s in (
            *f["observed"]["relationships"], *f["inferred"]["relationships"])]
        for ids, names in statements:
            total += 1
            if ids and all(i in records for i in ids):
                resolves += 1
                about += any(_mentions(records[i], names) for i in ids)
        rehearsed += 1
        truncated += rehearse(w, who, cfg).truncated
    return {"statements": total, "resolves": _share(resolves, total), "mentions_subject": _share(about, total),
            "routes_cut_short": _share(truncated, rehearsed)}


def _mentions(record: object, names: set[str]) -> bool:
    return any(str(v) in names for v in vars(record).values())
