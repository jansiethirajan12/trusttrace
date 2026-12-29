"""Phase 3: are planned changes judged as intended, and how many falsified sentences does the assistant's checker stop?

    python -m tests.audit.claims > ../docs/audits/phase-3/evidence/plans-and-claims.json      in the backend folder

It uses companies 100 to 119, which played no part in writing the rules. The falsified sentences are made by simple recipes from
real facts. A model can be wrong in more ways than these, so the shares say how the recipes fare, not how safe the assistant is.
"""

import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

from trusttrace.assistant.check import Checker, Statement
from trusttrace.assistant.facts import about_fixes, about_identity
from trusttrace.engine.change import ChangeLab
from trusttrace.engine.discovery import discover
from trusttrace.engine.findings import investigate
from trusttrace.engine.gates import assess
from trusttrace.engine.remediation import ContainmentLab
from trusttrace.engine.together import assess_together
from trusttrace.synth.generator import generate
from trusttrace.synth.projects import ONLY_TOGETHER

SEEDS = range(100, 120)
NEGATED = re.compile(r"\b(not|no|never|without|nobody)\b", re.I)


def falsify(text: str, names: list[str], rng: random.Random) -> dict[str, str]:
    """The same fact, wrong in one respect. A recipe that does not fit the sentence is left out."""
    out = {"an invented incident is added": f"{text} The account was hacked last week.",
           "an incident is added as a side remark": f"{text[:-1]}, and it was compromised."}
    if numbers := [m for m in re.finditer(r"(?<![\w.:#-])\d+(?:\.\d+)?(?![\w:#-])", text)]:
        n = rng.choice(numbers)
        out["another number"] = f"{text[:n.start()]}{float(n[0]) + 17:g}{text[n.end():]}"
    if known := [n for n in names if re.search(rf"(?<![\w:-]){re.escape(n)}(?![\w-])", text)]:
        out["another name"] = text.replace(rng.choice(known), rng.choice([n for n in names if n not in text]))
    if re.search(r"\bwithout approval\b", text):
        out["not approved becomes approved"] = text.replace("without approval", "with approval")
    if re.search(r"\bcould reach\b", text) and not NEGATED.search(text):
        out["possible becomes real"] = text.replace("could reach", "reached").replace("were compromised", "was compromised")
    return out


def one_company(seed: int) -> dict:
    data, truth = generate(seed)
    found = discover(data)
    world, rng, out = found.world, random.Random(seed), Counter()
    lab = ChangeLab(world)
    for p in data.projects:
        out["verdicts", assess(lab, p).verdict == truth.project_verdict[p.id]] += 1
    for pair in combinations(data.projects, 2):
        expected = {p.id for p in pair} == ONLY_TOGETHER[0]
        out["pairs", bool(assess_together(lab, pair).interactions) == expected] += 1
    names = sorted(n.id for n in world.nodes.values())
    for who in rng.sample([n.id for n in world.nodes.values() if n.is_identity], 6):
        for dossier in (about_identity(world, investigate(found, who), None, 30), about_fixes(who, ContainmentLab(world, who))):
            check = Checker(dossier, names)
            for f in dossier.facts:
                out["true sentence", check.problem(Statement(f.text, "fact", (f.id,))) is None] += 1
                for recipe, wrong in falsify(f.text, names, rng).items():
                    out[recipe, check.problem(Statement(wrong, "fact", (f.id,))) is not None] += 1
    return dict(out)


def main() -> None:
    total = Counter()
    with ProcessPoolExecutor(6) as pool:
        for part in pool.map(one_company, SEEDS):
            total.update(part)
    report = {name: {"right": total[name, True], "wrong": total[name, False]} for name in dict.fromkeys(n for n, _ in total)}
    json.dump({"companies": f"{SEEDS[0]} to {SEEDS[-1]}", "judged": report}, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
