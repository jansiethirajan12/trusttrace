"""The investigation package: one recorded finding with everything needed to question it, for somebody without access.

The ledger's hash covers the finding, its time, who recorded it, and a hash of every source record it cites. The records
themselves are added at export and compared with those hashes, here and again by whoever receives the package.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime

from .chain import Entry, Ledger

KIND = "trusttrace-investigation-package"
COVERED = ("The hash covers the finding, when it was recorded and by whom, and the hash of every source record it cites.")
COVERED_BEFORE = ("The hash covers the finding, when it was recorded and by whom. It does not cover the source records, which "
                  "were read from the stored snapshot at export.")  # entries recorded before record hashes existed
LIMIT = ("Hashes make changes visible, but whoever rewrites the whole ledger can also rebuild them. Compare the entry's "
         "hash with a copy that was kept somewhere else. Who exported the file, when, and what it says about the rest of the "
         "ledger are not covered by any hash.")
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


def digest(record: dict) -> str:
    """Hash of one source record, taken over exactly what an exported file contains."""
    body = json.dumps(json.loads(to_json(record)), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


def altered_records(payload: dict, records: list[dict]) -> list[str]:
    """Records that differ from what they were when the finding was recorded."""
    noted = payload.get("evidence_hashes") or {}
    return [r["id"] for r in records if r["id"] in noted and digest(r) != noted[r["id"]]]


def build_package(entry: Entry, ledger: Ledger, find: Callable[[str], dict | None], by: str, at: datetime) -> dict:
    ids = cited(entry.payload["finding"])
    records = {id: find(id) for id in ids}
    intact, message = ledger.verify()
    present = [r for r in records.values() if r]
    return json.loads(to_json({
        "kind": KIND, "version": 1, "exported_at": at, "exported_by": by, "warning": WARNING,
        "entry": asdict(entry),
        "integrity": {"entry_unchanged": Ledger.unchanged(entry), "ledger_intact": intact, "message": message,
                      "ledger_head": ledger.head, "limit": LIMIT, "altered_records": altered_records(entry.payload, present),
                      "covered": COVERED if entry.payload.get("evidence_hashes") else COVERED_BEFORE},
        "source_records": present,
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
        enclosed = [r["id"] for r in package["source_records"]]
        unchanged, wanted = Ledger.unchanged(entry), set(cited(entry.payload["finding"]))
        # A record that has a hash existed when the finding was recorded, so "not found" cannot excuse its absence
        if not all(isinstance(i, str) for i in [*enclosed, *package["records_not_found"]]):
            raise TypeError
        excused = set(package["records_not_found"]) - set(entry.payload.get("evidence_hashes") or {})
        altered = altered_records(entry.payload, package["source_records"])
    except (KeyError, TypeError, AttributeError):
        return False, "This is not a complete TrustTrace investigation package"
    if not unchanged:
        return False, "ALTERED: the finding does not match its hash"
    if altered:
        return False, (f"ALTERED: {len(altered)} source records differ from when the finding was recorded: "
                       f"{', '.join(altered[:5])}")
    if len(enclosed) > len(set(enclosed)) or set(enclosed) - wanted:
        return False, "ALTERED: the file contains source records that the finding does not cite, or the same one twice"
    if missing := wanted - set(enclosed) - excused:
        return False, f"INCOMPLETE: {len(missing)} cited records are not in the file"
    return True, (f"The finding matches its hash {entry.hash}\n"
                  f"{COVERED if entry.payload.get('evidence_hashes') else COVERED_BEFORE}\n{LIMIT}")
