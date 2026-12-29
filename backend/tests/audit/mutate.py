"""PART 4, mutation testing: break the code on purpose, one small change at a time. If no test notices, a test is missing.

    python tests/audit/mutate.py [how many] [random seed] [phase]     run it in the backend folder

The well-known tools for this do not run on Windows. This one works on copies in a temporary folder, never on the project.
"""

import ast
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
PHASES = {"1": ["engine/authority.py", "engine/attenuation.py", "engine/discovery.py", "engine/detections.py",
                "engine/graph.py",
           "engine/records.py", "engine/capability.py", "ledger/chain.py", "ledger/package.py"],
          "2": ["engine/attack.py", "engine/remediation.py", "engine/drift.py", "engine/history.py", "engine/debt.py"],
          "3": ["engine/change.py", "engine/gates.py", "engine/safer.py", "engine/together.py", "engine/snapshots.py",
                "assistant/check.py", "ledger/package.py"]}
PHASE = sys.argv[3] if len(sys.argv) > 3 else "1"
TARGETS = PHASES[PHASE]
TESTS = [f"tests/{t}.py" for t in {"1": (  # the quickest first: a failure ends the run
    "audit/test_units", "audit/test_regressions", "test_authority", "test_ledger", "test_company_and_discovery",
    "test_graph_over_time", "audit/test_functional", "audit/test_integrity", "test_package", "audit/test_properties"),
    "2": ("test_debt", "test_drift", "test_history", "test_rehearse_and_contain", "audit/test_response",
          "test_research_data"),
    "3": ("test_assistant_check", "test_change_impact", "test_gates", "test_safer", "test_together", "test_package",
          "test_projects", "test_snapshots", "audit/test_change_and_proof")}[PHASE]]
WORKERS = 6
SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
        ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.And: ast.Or, ast.Or: ast.And,
        ast.Add: ast.Sub, ast.Sub: ast.Add, ast.BitOr: ast.BitAnd, ast.BitAnd: ast.BitOr}


def places(tree: ast.AST) -> list[tuple[ast.AST, str, int]]:
    """Every spot that can be broken: (node, kind of change, position). Type hints and decorators calculate nothing."""
    out, silent = [], set()
    for n in ast.walk(tree):
        for part in (getattr(n, "annotation", None), getattr(n, "returns", None), *getattr(n, "decorator_list", [])):
            silent |= {id(x) for x in ast.walk(part)} if part else set()
    for n in ast.walk(tree):
        if id(n) in silent:
            continue
        if isinstance(n, ast.Compare):
            out += [(n, "ops", i) for i, op in enumerate(n.ops) if type(op) in SWAP]
        elif isinstance(n, (ast.BoolOp, ast.BinOp)) and type(n.op) in SWAP and hasattr(n, "lineno"):
            out.append((n, "op", 0))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            out.append((n, "drop not", 0))
        elif isinstance(n, ast.Constant) and type(n.value) in (bool, int, float):
            out.append((n, "value", 0))
    return out


def broken(source: str, which: int) -> tuple[str, str]:
    tree = ast.parse(source)
    node, kind, i = places(tree)[which]
    before = ast.unparse(node)
    if kind == "ops":
        node.ops[i] = SWAP[type(node.ops[i])]()
    elif kind == "op":
        node.op = SWAP[type(node.op)]()
    elif kind == "drop not":
        node.op, node.operand = ast.Not(), ast.UnaryOp(ast.Not(), node.operand)
    else:
        node.value = not node.value if isinstance(node.value, bool) else node.value + 1
    return ast.unparse(ast.fix_missing_locations(tree)), f"line {node.lineno}: {before}  ->  {ast.unparse(node)}"


def main() -> None:
    amount = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    sources = {t: (ROOT / "trusttrace" / t).read_text(encoding="utf-8") for t in TARGETS}
    every = [(t, i) for t, s in sources.items() for i in range(len(places(ast.parse(s))))]
    sample = random.Random(seed).sample(every, min(amount, len(every)))
    env = {k: v for k, v in os.environ.items() if not k.startswith("TRUSTTRACE_TEST")}

    with TemporaryDirectory() as folder:
        free: Queue[Path] = Queue()
        for n in range(WORKERS):
            copy = Path(folder) / str(n) / "backend"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".*_cache", ".env"))
            free.put(copy)

        def survives(job: tuple[str, int] | None) -> str | None:
            copy = free.get()
            try:
                if job:
                    target, which = job
                    code, what = broken(sources[target], which)
                    (copy / "trusttrace" / target).write_text(code, encoding="utf-8")
                try:
                    run = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "--timeout", "60", *TESTS], cwd=copy,
                                         env=env | {"PYTHONPATH": str(copy)}, capture_output=True, timeout=240)
                except subprocess.TimeoutExpired:
                    return None  # it hangs, which nobody would overlook
                if not job:
                    return "ok" if run.returncode == 0 else run.stdout.decode(errors="replace")[-2000:]
                return f"{target} {what}" if run.returncode == 0 else None
            finally:
                if job:
                    (copy / "trusttrace" / job[0]).write_text(sources[job[0]], encoding="utf-8")
                free.put(copy)

        if (healthy := survives(None)) != "ok":
            sys.exit(f"The tests must pass before anything is broken:\n{healthy}")
        with ThreadPoolExecutor(WORKERS) as pool:
            alive = [s for s in pool.map(survives, sample) if s]
    print(f"{len(every)} possible changes, {len(sample)} tried (random seed {seed}): "
          f"{len(sample) - len(alive)} noticed, {len(alive)} not noticed")
    print("\n".join(sorted(alive)))


if __name__ == "__main__":
    main()
