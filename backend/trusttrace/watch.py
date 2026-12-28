"""Drift and trust debt report. Run it from the backend folder:

    python -m trusttrace.watch                             whole company
    python -m trusttrace.watch --identity ci:build-08      one identity's story
"""

from __future__ import annotations

import argparse
from datetime import timedelta

from .config import Config
from .engine.debt import build_debt, risky_combinations
from .engine.discovery import discover
from .engine.drift import collect_signals
from .engine.history import DriftHistory, drift_history, timeline
from .synth.generator import START, generate


def sparkline(h: DriftHistory) -> str:
    """One character per week, on a fixed 0-100 scale so identities can be compared. Plain ASCII for any terminal."""
    marks = " .:-=+*#%@"
    return "".join(marks[min(9, int(s / 10))] for _, s in h.points)


def main() -> None:
    args = argparse.ArgumentParser(description="TrustTrace drift and trust debt")
    args.add_argument("--seed", type=int, default=7)
    args.add_argument("--identity", default="wl:batch-runner-03", help="whose timeline to show")
    opts = args.parse_args()

    cfg = Config()
    world, _ = generate(opts.seed)
    found = discover(world, cfg)
    if opts.identity not in found.world.nodes:
        args.error(f"unknown identity: {opts.identity}")
    signals = collect_signals(found, cfg)
    stories = {i: drift_history(i, s, START, world.now, cfg) for i, s in signals.items()}

    print(f"\nTRUST DRIFT  alert line {cfg.drift_alert:g}; one mark per week, darker = more drift")
    for h in sorted(stories.values(), key=lambda h: (-h.now.score, h.identity)):
        if h.now.score >= 15:
            flag = f"{h.pattern}, since {h.first_alert:%d %b}" if h.first_alert else "below alert"
            print(f"  {h.now.score:5.1f}  {h.identity:28} |{sparkline(h)}|  {flag}")

    who = opts.identity
    print(f"\nTIMELINE  {who}")
    for s in timeline(signals.get(who, [])):
        print(f"  {s.start:%d %b %Y}  {s.dimension:10} {s.detail}")
    if who in stories:
        h = stories[who]
        print(f"  Largest weekly rise {h.largest_step:g}, total now {h.now.score:g}. By dimension: {h.now.parts}")
    else:
        print("  No drift found.")

    debt = build_debt(found, signals, cfg)
    print("\nTRUST DEBT  points, not money")
    for months in (5, 3, 1, 0):
        when = world.now - timedelta(days=30 * months)
        print(f"  {when:%d %b %Y}  {debt.total(when):7.1f}")
    later = world.now + timedelta(days=90)
    print(f"  {later:%d %b %Y}  {debt.total(later):7.1f}  projected, if nothing is fixed and nothing new appears")
    print("  Best things to fix first:")
    for p in debt.payoffs(world.now)[:5]:
        print(f"    saves {p.saves:5.1f}  {p.item.identity}: {p.item.detail}")

    print("\nSMALL PROBLEMS THAT ADD UP  (simulation)")
    for c in risky_combinations(found.world, debt, cfg):
        print(f"  {c.identity}: {len(c.items)} minor permissions. Worst one alone exposes {c.worst_alone:g}, "
              f"together {c.together:g}")


if __name__ == "__main__":
    main()
