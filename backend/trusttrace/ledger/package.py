"""The investigation package: one recorded finding with everything needed to question it, for somebody without access.

The ledger's hash covers the finding, its time and who recorded it. The source records are added at export and are NOT
covered by it; they come from a stored snapshot, which is never edited. The package says so itself.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime

from .chain import Entry, Ledger

KIND = "trusttrace-investigation-package"
COVERED = ("The hash covers the finding, when it was recorded and by whom. It does not cover the source records, which "
           "were read from the stored snapshot at export.")
LIMIT = ("Hashes make changes visible, but whoever rewrites the whole ledger can also rebuild them. Compare the entry's "
         "hash with a copy that was kept somewhere else.")
WARNING = ("All data is fictional. Reachable means that the permissions allow it, not that a vulnerability was confirmed. "
           "Nothing in a real system was changed.")


def cited(finding: object) -> list[str]:
    """Every record id that appears under "evidence", at any depth, in the order it is first mentioned."""
    out: dict[str, None] = {}

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                if key == "evidence" and isinstance(inner, list):
                    out.update(dict.fromkeys(i for i in inner if isinstance(i, str)))
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(finding)
    return list(out)


def build_package(entry: Entry, ledger: Ledger, find: Callable[[str], dict | None], by: str, at: datetime) -> dict:
    ids = cited(entry.payload["finding"])
    records = {id: find(id) for id in ids}
    intact, message = ledger.verify()
    return json.loads(to_json({
        "kind": KIND, "version": 1, "exported_at": at, "exported_by": by, "warning": WARNING,
        "entry": asdict(entry),
        "integrity": {"entry_unchanged": Ledger.unchanged(entry), "ledger_intact": intact, "message": message,
                      "ledger_head": ledger.head, "covered": COVERED, "limit": LIMIT},
        "source_records": [r for r in records.values() if r],
        "records_not_found": [id for id, r in records.items() if not r]}))


def to_json(package: dict) -> str:
    def plain(value: object) -> str:
        if isinstance(value, date):
            return value.isoformat()
        raise TypeError(f"cannot export {type(value).__name__}")

    return json.dumps(package, indent=2, default=plain)


def check_package(package: object) -> tuple[bool, str]:
    """Checks an exported file without any database, so the person who receives it can do this alone."""
    try:
        if package["kind"] != KIND:
            return False, "This is not a TrustTrace investigation package"
        entry = Entry(**package["entry"])
        present = {r["id"] for r in package["source_records"]} | set(package["records_not_found"])
        unchanged, wanted = Ledger.unchanged(entry), set(cited(entry.payload["finding"]))
    except (KeyError, TypeError):
        return False, "This is not a complete TrustTrace investigation package"
    if not unchanged:
        return False, "ALTERED: the finding does not match its hash"
    if missing := wanted - present:
        return False, f"INCOMPLETE: {len(missing)} cited records were removed from the file"
    return True, (f"The finding matches its hash {entry.hash}\n{COVERED}\n{LIMIT}")
