"""How good is the search for a fix? Compares its answer with trying every combination of up to three fixes.

    python -m tests.audit.search > ../docs/audits/phase-2/evidence/fix-search.json        needs about a minute
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

from trusttrace.config import Config
from trusttrace.engine.discovery import discover
from trusttrace.engine.remediation import ContainmentLab
from trusttrace.synth.generator import generate

CFG = Config()


def one_company(seed: int) -> list[dict]:
    world, out = discover(generate(seed)[0]).world, []
    for n in sorted(world.nodes):
        if not world.nodes[n].is_identity:
            continue
        lab = ContainmentLab(world, n, CFG)
        if not lab.before.targets:
            continue
        found = lab.recommend()
        single = [lab.test(f) for f in lab.candidates()]
        # Fixes that lead to the same state are the same fix, and one that breaks work alone also breaks it in company
        harmless = list({(o.now_safe, o.exposure_after, o.label): o for o in single if o.safe}.values())
        best = {1: min((o.exposure_after for o in harmless), default=lab.before.exposure)}
        for size in range(2, CFG.max_changes + 1):
            tries = (lab.test(*(o.fixes[0] for o in c)) for c in combinations(harmless, size))
            best[size] = min([best[size - 1], *(t.exposure_after for t in tries if t.safe)])
        enough = [s for s, e in best.items() if 1 - e / lab.before.exposure >= CFG.minimum_reduction]
        out.append({"seed": seed, "identity": n, "exposure": lab.before.exposure, "fixes_tried_one_by_one": len(single),
                    "best_without_harm": best[CFG.max_changes], "fewest_changes": min(enough, default=None),
                    "found": found and found.exposure_after, "found_safe": bool(found and found.safe),
                    "found_changes": found and len(found.fixes)})
    return out


def main() -> None:
    seeds = range(200, 200 + (int(sys.argv[1]) if len(sys.argv) > 1 else 6))
    with ProcessPoolExecutor(6) as pool:
        cases = [c for part in pool.map(one_company, seeds) for c in part]
    possible = [c for c in cases if c["fewest_changes"]]
    worse = [c for c in possible if not c["found_safe"] or c["found"] > c["best_without_harm"]]
    more = sum(c["found_changes"] > c["fewest_changes"] for c in possible if c not in worse)
    print(json.dumps({"companies": len(seeds), "rehearsals": len(cases), "a_harmless_fix_exists": len(possible),
                      "search_found_an_equally_good_one": len(possible) - len(worse), "worse": worse,
                      "of_these_with_more_changes_than_half_the_effect_needs": more,
                      "only_a_disruptive_fix": sum(c["found"] is not None and not c["found_safe"] for c in cases),
                      "no_fix": sum(c["found"] is None for c in cases)}, indent=1))


if __name__ == "__main__":
    main()
