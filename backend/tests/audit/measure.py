"""AUDIT E: measures the Phase 1 core. Prints JSON; needs about a minute. Run it in the backend folder on a computer that is
otherwise idle:

    python -m tests.audit.measure > ../docs/audits/phase-1/evidence/measurements.json

Targets were written down before this script first ran. They are listed beside the results and never replace them.
"""

import json
import platform
import random
import sys
import time
import tracemalloc
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from trusttrace.engine.attenuation import check_delegations
from trusttrace.engine.authority import effective_authority, trace_lineage
from trusttrace.engine.detections import detect
from trusttrace.engine.discovery import discover
from trusttrace.engine.graph import graph_at
from trusttrace.research.datasets import _damage
from trusttrace.research.run import _copies
from trusttrace.synth.generator import generate

SEEDS = range(100, 120)  # none of them was used while the rules were written
TARGETS = {"graph of the demo company": "below 1 s", "one lineage": "below 50 ms", "one question to the API": "below 200 ms"}


def one_company(job: tuple[int, bool]) -> dict:
    seed, damaged = job
    world, truth = generate(seed)
    if damaged:
        world = _damage(world, random.Random(seed))
    found = discover(world)
    authority = effective_authority(found.world)
    planted = {(s.rule, s.subject) for s in truth.scenarios}
    reported = {(d.rule, d.subject) for d in detect(found, authority=authority)}
    lineage = [(x := trace_lineage(found.world, who, perm, authority)) is not None and x.chain == chain
               for (who, perm), chain in truth.lineage.items()]
    edges = graph_at(found).edges
    known = {(d.parent, d.child) for d in world.delegations} | set(truth.hidden_links)
    drawn = {(e.source, e.target) for e in edges if e.kind in ("delegates_to", "possible_link")}
    planted_tokens = {(e.actor, e.target) for e in world.events if e.type == "token.minted" and e.success}
    ids = {n.id for n in graph_at(found).nodes}
    return {
        "right": len(planted & reported), "missed": sorted(planted - reported), "extra": sorted(reported - planted),
        "lineage": [sum(lineage), len(lineage)],
        "expansions": {c.delegation.child for c in check_delegations(found.world, authority)
                       if c.verdict == "expands authority"} == truth.expected("authority-expansion"),
        "links": [len(drawn & (known | planted_tokens)), len(drawn),
                  len(set(truth.hidden_links) & drawn), len(truth.hidden_links)],
        "invalid_edges": sum(not {e.source, e.target} <= ids for e in edges),
        "duplicate_edges": len(edges) - len({(*e.key, e.status) for e in edges})}


def quality(pool: ProcessPoolExecutor, damaged: bool) -> dict:
    rows = list(pool.map(one_company, [(s, damaged) for s in SEEDS]))
    right = sum(r["right"] for r in rows)
    missed, extra = ([m for r in rows for m in r[key]] for key in ("missed", "extra"))
    a, b, c, d = (sum(r["links"][i] for r in rows) for i in range(4))
    return {
        "companies": len(rows), "true_positives": right, "false_positives": len(extra), "false_negatives": len(missed),
        "precision": round(right / (right + len(extra)), 4), "recall": round(right / (right + len(missed)), 4),
        "missed_by_rule": Counter(m[0] for m in missed), "extra_by_rule": Counter(m[0] for m in extra),
        "lineage_correct": [sum(r["lineage"][0] for r in rows), sum(r["lineage"][1] for r in rows)],
        "expansions_exactly_right_in": sum(r["expansions"] for r in rows),
        "hidden_links": {"precision_of_all_links_drawn": round(a / b, 4), "recall_of_planted_hidden_links": round(c / d, 4)},
        "invalid_edges": sum(r["invalid_edges"] for r in rows), "duplicate_edges": sum(r["duplicate_edges"] for r in rows)}


def ms(action, times: int = 5) -> float:
    taken = []
    for _ in range(times):
        start = time.perf_counter()
        action()
        taken.append((time.perf_counter() - start) * 1000)
    return round(median(taken), 2)


def speed() -> list[dict]:
    rows, world = [], generate(7)[0]
    for n in (1, 2, 4, 8):
        big, who = _copies(world, n), "agent:ledger-sweeper" + ("" if n == 1 else "~0")
        repeat = 5 if n < 4 else 2
        found = discover(big)
        authority = effective_authority(found.world)
        perm = next(iter(authority[who]))
        row = {"copies": n, "nodes": len(big.nodes), "events": len(big.events),
               "discovery_ms": ms(lambda big=big: discover(big), repeat),
               "graph_ms": ms(lambda found=found: graph_at(found), repeat),
               "authority_ms": ms(lambda found=found: effective_authority(found.world), repeat),
               "lineage_ms": ms(lambda f=found, w=who, p=perm, a=authority: trace_lineage(f.world, w, p, a), repeat),
               "detections_ms": ms(lambda f=found, a=authority: detect(f, authority=a), repeat)}
        tracemalloc.start()
        discover(big)
        row["discovery_peak_memory_mb"] = round(tracemalloc.get_traced_memory()[1] / 1e6, 1)
        tracemalloc.stop()
        rows.append(row)
    return rows


def api_latency() -> dict[str, float]:
    import logging

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from apitools import Api

    from trusttrace.db.engine import connect, migrate
    from trusttrace.seeding import seed
    who, out = "/identities/agent:ledger-sweeper", {}
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        engine = connect(f"sqlite:///{(Path(folder) / 'x.db').as_posix()}")
        migrate(engine)
        seed(engine, 7)
        api = Api(engine.url.render_as_string(hide_password=False))
        logging.getLogger("trusttrace").setLevel(logging.WARNING)
        start = time.perf_counter()
        api.viewer.get("/overview")
        out["first question after a start (loads and analyses everything)"] = round((time.perf_counter() - start) * 1000, 1)
        for path in ("/overview", "/graph", "/identities", "/issues", "/delegations", who + "/authority",
                     who + "/lineage?resource=app:payments-core&action=admin"):
            assert api.viewer.get(path).status_code == 200
            out[path] = ms(lambda path=path: api.viewer.get(path), 20)
        api.db.dispose()
        engine.dispose()
    return out


def main() -> None:
    timing, latency = speed(), api_latency()  # first, while nothing else runs
    with ProcessPoolExecutor(6) as pool:
        full, damaged = quality(pool, False), quality(pool, True)
    print(json.dumps({
        "computer": f"{platform.system()}, Python {platform.python_version()}", "seeds": [SEEDS[0], SEEDS[-1]],
        "targets": TARGETS, "complete_records": full, "damaged_records": damaged, "speed": timing,
        "api_median_ms_sqlite_in_process": latency}, indent=1))


if __name__ == "__main__":
    main()
