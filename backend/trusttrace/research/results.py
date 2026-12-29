"""Reads the stored results. The API uses only this file and experiments.py, neither of which touches the known answers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent
FILE = HERE / "results.json"
APART = ("results.py", "report.py", "experiments.py", "experiment_run.py")  # these cannot change what the evaluation measures


def fingerprint() -> str:
    """Changes when any code that could change a result changes. This is how old results are recognised as old."""
    root, digest = HERE.parent, hashlib.sha256()
    files = [root / "config.py", root / "domain.py", *(root / "engine").glob("*.py"), *(root / "synth").glob("*.py"),
             *(f for f in HERE.glob("*.py") if f.name not in APART)]
    for file in sorted(files, key=lambda f: f.relative_to(root).as_posix()):
        digest.update(file.relative_to(root).as_posix().encode() + b"\0" + file.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def read_results(file: Path = FILE) -> dict | None:
    """None means the experiments have not been run. Nothing is ever filled in for a missing result."""
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None
