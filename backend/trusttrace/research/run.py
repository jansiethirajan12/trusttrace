"""Runs the whole evaluation and stores the results. From the backend folder:

    python -m trusttrace.research.run            about three minutes; writes trusttrace/research/results.json
    python -m trusttrace.research.run --check    repeats it and compares with the stored results; writes nothing

Everything except the timing section comes out the same on every computer.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from statistics import fmean, median

from ..config import Config
from ..domain import Perm, World
from ..engine.attack import attack_graph, rehearse
from ..engine.discovery import discover
from ..engine.drift import collect_signals
from ..engine.remediation import ContainmentLab
from ..synth.generator import generate
from . import protocol as p
from .datasets import Losses, make_case
from .measures import (
    alert_quality,
    containment,
    discovery_and_authority,
    healthy,
    reach_coverage,
    traceability,
    weekly_scores,
)
from .results import FILE, fingerprint
from .statistics import difference, lowest_line, summary

CFG = Config()
Values = dict[str, dict[str, list]]  # approach -> measure -> one value per company


def _highest_scores(job: tuple[str, int]) -> dict[str, list[float]]:
    """For each approach, the highest score that every healthy identity ever had. Healthy ones without a score count as 0."""
    case = make_case(*job)
    scores = weekly_scores(case, CFG)
    return {name: [max((s for _, s in scores[name].get(who, [])), default=0.0) for who in sorted(healthy(case))]
            for name in scores}


def _calibrate(pool: ProcessPoolExecutor) -> dict[str, dict[str, float]]:
    """Choose alert lines on the calibration companies, which are never measured."""
    lines: dict[str, dict[str, float]] = {}
    for dataset in p.DATASETS:
        companies = list(pool.map(_highest_scores, [(dataset, seed) for seed in p.CALIBRATION_SEEDS]))
        lines[dataset] = {}
        for name in p.APPROACHES:
            tops = [company[name] for company in companies]
            tried = {0.1} | {round(top + 0.1, 1) for company in tops for top in company if top}
            rates = {line: fmean(fmean(top >= line for top in company) for company in tops) for line in tried}
            lines[dataset][name] = lowest_line(rates, p.MAX_FALSE_ALARMS)
        lines[dataset]["temporal-shipped"] = CFG.drift_alert  # the line used in the website, not tuned here
    return lines


def measure_company(job: tuple[str, int, dict[str, float], Losses | None]) -> dict:
    dataset, seed, lines, lost = job
    case = make_case(dataset, seed, lost)
    rows: dict[str, dict] = defaultdict(dict)
    for part in (discovery_and_authority(case, CFG), reach_coverage(case, CFG),
                 alert_quality(case, weekly_scores(case, CFG), lines)):
        for name, values in part.items():
            rows[name] |= values
    return {"approaches": rows, "containment": containment(case, CFG), "evidence": {"all": traceability(case, CFG)}}


def collect(companies: list[dict], group: str) -> Values:
    out: Values = defaultdict(lambda: defaultdict(list))
    for company in companies:
        for name, measures in company[group].items():
            for measure, value in measures.items():
                out[name][measure].append(None if value is None else round(value, 4))
    return {name: dict(measures) for name, measures in out.items()}


def judge(raw: dict[str, dict[str, Values]]) -> list[dict]:
    """Apply the rules from protocol.py. Nothing here is a matter of opinion."""
    answers = []
    for h in p.HYPOTHESES:
        numbers, held = {}, 0
        for dataset in p.JUDGED_ON:
            a, c = raw[dataset]["approaches"], raw[dataset]["containment"]
            if h.id == "H1":
                d = {"links_recall": difference(a["temporal"]["links_recall"], a["static"]["links_recall"])}
                held += d["links_recall"]["low"] > 0
            elif h.id == "H2":
                d = {"inflation_recall": difference(a["graph"]["inflation_recall"], a["static"]["inflation_recall"])}
                held += d["inflation_recall"]["low"] > 0
            elif h.id == "H3":
                d = {"gradual_delay_days": difference(a["temporal"]["gradual_delay_days"], a["static"]["gradual_delay_days"])}
                held += d["gradual_delay_days"]["high"] < 0
            else:
                d = {m: difference(c["recommended"][m], c["disable"][m]) for m in ("disruption", "reduction")}
                held += d["disruption"]["high"] < 0 and d["reduction"]["low"] >= -p.SIMILAR_REDUCTION
            numbers[dataset] = d
        verdict = {2: "supported", 1: "mixed", 0: "not supported"}[held]
        answers.append({**asdict(h), "verdict": verdict, "differences": numbers})
    return answers


def _copies(world: World, n: int) -> World:
    """n separate copies of the company in one, to see how the time grows."""
    if n == 1:
        return world

    def new(id: str | None, i: int) -> str | None:
        return id and f"{id}~{i}"

    def perm(x: Perm, i: int) -> Perm:
        return Perm(new(x.resource, i), x.action)

    def scope(xs, i: int) -> frozenset[Perm]:
        return frozenset(perm(x, i) for x in xs)

    r = range(n)
    return replace(
        world, workflows=(), projects=(),
        nodes={new(k, i): replace(v, id=new(k, i), owner=new(v.owner, i), runs_as=new(v.runs_as, i), vendor=new(v.vendor, i))
               for i in r for k, v in world.nodes.items()},
        grants=tuple(replace(g, id=new(g.id, i), principal=new(g.principal, i), perm=perm(g.perm, i))
                     for i in r for g in world.grants),
        delegations=tuple(replace(d, id=new(d.id, i), parent=new(d.parent, i), child=new(d.child, i), scope=scope(d.scope, i))
                          for i in r for d in world.delegations),
        credentials=tuple(replace(c, id=new(c.id, i), subject=new(c.subject, i), stored_in=new(c.stored_in, i))
                          for i in r for c in world.credentials),
        approvals=tuple(replace(a, id=new(a.id, i), subject=new(a.subject, i), scope=scope(a.scope, i))
                        for i in r for a in world.approvals),
        dependencies=tuple(replace(d, source=new(d.source, i), target=new(d.target, i)) for i in r for d in world.dependencies),
        events=tuple(sorted((replace(e, id=new(e.id, i), actor=new(e.actor, i), target=new(e.target, i), trace=new(e.trace, i),
                                     credential=new(e.credential, i), scope=scope(e.scope, i))
                             for i in r for e in world.events), key=lambda e: (e.ts, e.id))))


def timing() -> dict:
    """Median of three runs, in seconds. Runs alone, after the other processes have ended."""
    world, _ = generate(1, identity_problems=False)
    rows = []
    for n in p.SIZES:
        big, agent = _copies(world, n), "agent:ledger-sweeper" if n == 1 else "agent:ledger-sweeper~0"
        taken: dict[str, list[float]] = defaultdict(list)
        for _ in range(3):
            clock = [time.perf_counter()]
            found = discover(big, CFG)
            clock.append(time.perf_counter())
            collect_signals(found, CFG)
            clock.append(time.perf_counter())
            rehearse(found.world, agent, CFG, graph=attack_graph(found.world))
            clock.append(time.perf_counter())
            ContainmentLab(found.world, agent, CFG).recommend()
            clock.append(time.perf_counter())
            for step, a, b in zip(("discover", "drift", "rehearse", "contain"), clock, clock[1:], strict=False):
                taken[step].append(b - a)
        rows.append({"copies": n, "nodes": len(big.nodes), "events": len(big.events),
                     "seconds": {step: round(median(t), 4) for step, t in taken.items()}})
    return {"computer": f"{platform.system()}, {os.cpu_count()} logical processors, Python {platform.python_version()}",
            "rows": rows}


def evaluate(workers: int) -> dict:
    raw: dict[str, dict[str, Values]] = {}
    with ProcessPoolExecutor(workers) as pool:
        lines = _calibrate(pool)
        jobs = [(dataset, seed, lines[dataset], None) for dataset in p.DATASETS for seed in p.TEST_SEEDS]
        done = list(pool.map(measure_company, jobs))
    for i, dataset in enumerate(p.DATASETS):
        mine = done[i * len(p.TEST_SEEDS):(i + 1) * len(p.TEST_SEEDS)]
        raw[dataset] = {group: collect(mine, group) for group in ("approaches", "containment", "evidence")}
    return {
        "setup": {"test_seeds": list(p.TEST_SEEDS), "calibration_seeds": list(p.CALIBRATION_SEEDS), "datasets": p.DATASETS,
                  "approaches": p.APPROACHES, "review_days": p.REVIEW_DAYS, "max_false_alarms": p.MAX_FALSE_ALARMS,
                  "verdict_rule": p.VERDICT_RULE, "alert_lines": lines, "config": asdict(CFG)},
        "hypotheses": judge(raw),
        "summary": {d: {g: {name: {m: summary(v) for m, v in ms.items()} for name, ms in names.items()}
                        for g, names in groups.items()} for d, groups in raw.items()},
        "companies": raw}


def main() -> None:
    args = argparse.ArgumentParser(description="Evaluate TrustTrace on companies with known answers")
    args.add_argument("--check", action="store_true", help="compare with the stored results instead of storing new ones")
    args.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    opts = args.parse_args()
    started = time.perf_counter()
    results = json.loads(json.dumps(evaluate(opts.workers)))
    if opts.check:
        stored = json.loads(FILE.read_text(encoding="utf-8"))
        different = [part for part in results if results[part] != stored.get(part)]
        print("Different from the stored results: " + ", ".join(different) if different else "Same as the stored results.")
        sys.exit(bool(different))
    results = {"fingerprint": fingerprint(), **results, "timing": timing()}
    FILE.write_text(json.dumps(results, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"Stored {FILE.name} after {time.perf_counter() - started:.0f} s")
    for h in results["hypotheses"]:
        print(f"  {h['id']} {h['verdict']}")


if __name__ == "__main__":
    main()
