"""The five-step demo. Run it from the backend folder:

    python -m trusttrace.demo            pauses after each step
    python -m trusttrace.demo --no-pause runs straight through
"""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from .domain import Perm
from .engine.attack import RULES, compete
from .engine.authority import authority_inflation, effective_authority, trace_lineage
from .engine.discovery import discover
from .engine.findings import investigate
from .engine.remediation import ContainmentLab, Fix
from .ledger.chain import Ledger
from .synth.generator import generate


def main() -> None:
    args = argparse.ArgumentParser(description="TrustTrace demo: the forgotten agent")
    args.add_argument("--seed", type=int, default=7)
    args.add_argument("--no-pause", action="store_true")
    opts = args.parse_args()

    def step(title: str, why: str) -> None:
        if not opts.no_pause:
            input("\n[Enter for the next step] ")
        print(f"\n{'=' * 78}\n{title}\n{why}\n{'-' * 78}")

    world, _ = generate(opts.seed)
    print(f"Halden Freight (fictional): {len(world.nodes)} registered items, "
          f"{len(world.grants)} permissions, {len(world.events)} log events")

    step("1. DISCOVER", "Who is active in the logs but missing from the registry?")
    found = discover(world)
    for i in found.issues:
        print(f"  {i.rule:24} {i.subject}: {i.detail}")
    print("\n  Links between identities that the registry does not mention:")
    for r in found.hidden:
        print(f"  [{r.status} {r.confidence:.0%}] {r.source} -> {r.target}\n      {r.explanation}")

    who, admin = "agent:ledger-sweeper", Perm("app:payments-core", "admin")
    step("2. INVESTIGATE (Authority DNA)", f"How did {who} get its power, and who approved it?")
    authority = effective_authority(found.world)
    line = trace_lineage(found.world, who, admin, authority)
    print(f"  {admin}\n  {' -> '.join(line.chain)}")
    for holder, approval in line.approvals:
        print(f"    {holder:28} {'approved (' + approval + ')' if approval else 'NO APPROVAL'}")
    print(f"  Approval was lost at: {line.approval_lost_at}\n  Times {who} used it: {line.times_used}")
    inf = authority_inflation(found.world, who, authority)
    print(f"  Authority Inflation: {inf.share:.0%} of its authority was never approved for it")
    for p, w in inf.excess:
        print(f"    {w:>5g}  {p}")

    step("3. REHEARSE", f"SIMULATION: what could an attacker controlling {who} reach?")
    lab = ContainmentLab(found.world, who)
    for t, v in lab.before.targets.items():
        print(f"  {t:28} value {v:g}")
    print(f"  Total exposure {lab.before.exposure:g}, through {len(lab.before.paths)} paths")
    for p in lab.before.paths:
        print(f"    {' -> '.join(p.nodes)}")
    print("  Rules used:")
    for rule in sorted({x for p in lab.before.paths for x in p.rules}):
        print(f"    {rule}: {RULES[rule]}")
    for name, p in compete(found.world, lab.before).items():
        print(f"  {name:22} {' -> '.join(p.nodes) if p else 'none from here'}")

    step("4. CONTAIN", "SIMULATION: which fix removes the most risk without breaking real work?")
    token = next(d.id for d in found.world.delegations if d.child == who)
    best = lab.recommend()
    options = [lab.test(Fix("disable-identity", who)), lab.test(Fix("remove-delegation", ref=token)),
               lab.test(Fix("revoke-permission", who, admin)), best]
    for name, o in zip(["Disable the agent", "Remove the delegation", "Revoke one permission", "ENGINE'S CHOICE"],
                       options, strict=True):
        print(f"  {name}: {o.label}\n    removes {o.reduction:.0%} of exposure, paths {o.paths_before} -> {o.paths_after}, "
              f"unapproved authority removed company-wide {o.unapproved_removed:g}")
        print(f"    breaks: {', '.join(w.name for w in o.broken) or 'nothing known'}")
    print(f"  Still exposed after the engine's choice: {', '.join(best.still_exposed) or 'nothing'}")

    step("5. PROVE", "Record the conclusion so that later changes to it can be detected.")
    ledger, when = Ledger(), found.world.now.isoformat()
    for identity in sorted({i.subject for i in found.issues}):
        e = ledger.append(investigate(found, identity), when)
        print(f"  entry {e.seq}: {e.payload['id']} {identity}  {e.hash[:16]}...")
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / "ledger.json").write_text(ledger.dumps(), encoding="utf-8")
    print(f"  Check the ledger: {ledger.verify()[1]}. Saved to {out / 'ledger.json'}")
    forged = Ledger(list(ledger.entries))
    forged.entries[0] = replace(forged.entries[0], payload={**forged.entries[0].payload, "rules": []})
    print(f"  Now quietly edit entry 1 of a copy: {forged.verify()[1]}")


if __name__ == "__main__":
    main()
