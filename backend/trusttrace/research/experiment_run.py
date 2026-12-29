"""Runs one small experiment. The website starts this as a process of its own, because it knows the right answers.

    python -m trusttrace.research.experiment_run --companies 3 --lost-approvals 20
    python -m trusttrace.research.experiment_run --check experiment-1.json       repeats a downloaded one and compares

It takes about 7 seconds per company, twice that if records are missing.
It prints one JSON object per line: {"done": 1, "of": 3} after each company, and {"result": ...} at the end.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import fields
from pathlib import Path

from .datasets import Losses
from .experiments import APPROACHES, COMPARED, Settings
from .results import read_results
from .run import collect, measure_company
from .statistics import difference, summary


def _published(results: dict, dataset: str, seeds: tuple[int, ...], group: str) -> dict:
    """The stored values of just these companies."""
    at = [results["setup"]["test_seeds"].index(s) for s in seeds]
    return {name: {m: [values[i] for i in at] for m, values in measures.items()}
            for name, measures in results["companies"][dataset][group].items()}


def run(s: Settings, results: dict, tell: Callable[[int, int], None] = lambda done, of: None) -> dict:
    lines, losing, done = results["setup"]["alert_lines"][s.lines_of], any(s.losses), 0

    def measure(lost: Losses | None) -> dict:
        nonlocal done
        companies = []
        for seed in s.seeds:
            companies.append(measure_company((s.problems, seed, lines, lost)))
            done += 1
            tell(done, s.measurements)
        return {group: collect(companies, group) for group in ("approaches", "containment")}

    raw = measure(Losses(*(x / 100 for x in s.losses)) if losing else None)
    change = None
    if losing:  # the same companies and the same alert lines again, so that nothing but the missing records differs
        whole = measure(None)["approaches"]
        change = {a: {m: difference(raw["approaches"][a][m], whole[a][m]) for m in COMPARED} for a in APPROACHES}
    same = None
    if s.published_as and s.was_published():
        same = all(raw[g] == _published(results, s.published_as, s.seeds, g) for g in raw)
    return {"alert_lines": lines, "companies": raw, "change": change, "matches_published": same,
            "summary": {g: {name: {m: summary(v) for m, v in ms.items()} for name, ms in names.items()}
                        for g, names in raw.items()}}


def main() -> None:
    args = argparse.ArgumentParser(description="Run a small experiment on made-up companies")
    for f in fields(Settings):
        args.add_argument(f"--{f.name.replace('_', '-')}", type=type(f.default), default=f.default)
    args.add_argument("--check", type=Path, help="an experiment downloaded as JSON: repeat it and compare")
    opts = vars(args.parse_args())
    file = opts.pop("check")
    stored = json.loads(file.read_text(encoding="utf-8")) if file else None
    try:
        settings = Settings(**(stored["settings"] if stored else opts))
    except (KeyError, TypeError, ValueError) as e:
        args.error(str(e))
    if (results := read_results()) is None:
        sys.exit("The evaluation has not been run, so there are no alert lines. Run: python -m trusttrace.research.run")

    def tell(done: int, of: int) -> None:
        print(json.dumps({"done": done, "of": of}), flush=True)

    result = json.loads(json.dumps(run(settings, results, tell)))
    if stored:
        same = result == stored["result"]
        print("Same result." if same else "DIFFERENT result. Was it made with another version of the code?")
        sys.exit(not same)
    print(json.dumps({"result": result}), flush=True)


if __name__ == "__main__":
    main()
