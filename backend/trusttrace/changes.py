"""Pre-deployment trust assessments in the terminal. Run it from the backend folder:

    python -m trusttrace.changes                                   all planned projects
    python -m trusttrace.changes --project prj-cloud-settlement    one project in full
"""

from __future__ import annotations

import argparse

from .engine.change import ChangeLab
from .engine.discovery import discover
from .engine.gates import Assessment, assess
from .engine.safer import find_safer
from .synth.generator import generate

MARKS = {"pass": "ok  ", "fail": "FAIL", "evidence missing": "????", "not applicable": "  - "}


def _show_gates(a: Assessment) -> None:
    for g in a.gates:
        print(f"    [{MARKS[g.status]}] {g.title}")
        for reason in g.reasons:
            print(f"             {reason}")


def show(lab: ChangeLab, a: Assessment) -> None:
    p, i = a.project, a.impact
    print(f"\n{'=' * 78}\n{p.name}  ({p.kind}, planned for {p.go_live:%d %b %Y})\n{p.summary}\n{'-' * 78}")
    print("  SIMULATION: the company as if this were already live\n")
    print(f"  New identities: {', '.join(i.new_identities) or 'none'}")
    print(f"  New systems: {', '.join(i.new_systems) or 'none'}")
    print(f"  New trust relationships: {len(i.links)}")
    for link in i.control:
        print(f"  New privilege dependency: {link.detail}")
    print(f"  Exposure added {i.added:g}, removed {i.removed:g}")
    for r in i.reach:
        if r.rise:
            print(f"    {r.before:5g} -> {r.after:<5g} {r.identity} ({'new' if r.is_new else 'EXISTING'})")
            if r.new_paths:
                print(f"                   {len(r.new_paths)} new paths, for example {' -> '.join(r.new_paths[0].nodes)}")
    print("\n  Security gates")
    _show_gates(a)
    missing = [e for e in a.evidence if e.status == "missing"]
    print(f"\n  Evidence: {len(a.evidence) - len(missing)} provided, {len(missing)} missing")
    for e in missing:
        print(f"    {e.kind}: {e.about} ({e.why})")
    print(f"\n  VERDICT: {a.verdict.upper()}  (advice; a person decides)")
    if safer := find_safer(lab, a):
        print("\n  A safer version that still does the job")
        for t in safer.tweaks:
            print(f"    - {t.label}")
        after = safer.assessment
        print(f"    Exposure added {i.added:g} -> {after.impact.added:g}. Verdict: {after.verdict}")
        if after.failed:
            print(f"    Still needs a person: {', '.join(after.failed)}")


def main() -> None:
    args = argparse.ArgumentParser(description="TrustTrace change lab")
    args.add_argument("--seed", type=int, default=7)
    args.add_argument("--project", help="show one project in full")
    opts = args.parse_args()
    world = discover(generate(opts.seed)[0]).world
    lab = ChangeLab(world)
    judged = {p.id: assess(lab, p) for p in world.projects}
    if opts.project:
        if opts.project not in judged:
            args.error(f"unknown project. Choose from: {', '.join(judged)}")
        show(lab, judged[opts.project])
        return
    print("\nPLANNED CHANGES  (simulation; the verdict is advice)")
    for id, a in judged.items():
        print(f"  {a.verdict.upper():16} {id:22} +{a.impact.added:<4g} -{a.impact.removed:<4g} "
              f"{', '.join(a.failed) or 'no gate failed'}")
    print("\nAdd --project ID to see one in full.")


if __name__ == "__main__":
    main()
