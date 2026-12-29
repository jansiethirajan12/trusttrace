"""PROVE: an evidence ledger that shows if a past record was changed.

Each entry's hash covers its content AND the previous entry's hash, so editing an old entry breaks
every link after it. This is tamper-EVIDENT, not tamper-proof: someone able to rewrite the whole
ledger could rebuild every hash. Storing the latest hash somewhere else is what exposes that.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

GENESIS = "0" * 64


@dataclass(frozen=True)
class Entry:
    seq: int
    recorded_at: str
    payload: dict
    previous: str
    hash: str


def _digest(seq: int, recorded_at: str, payload: dict, previous: str) -> str:
    # Sorted keys and fixed separators: the same content must always give the same bytes
    body = json.dumps([seq, recorded_at, payload, previous], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


class Ledger:
    def __init__(self, entries: list[Entry] | None = None):
        self.entries = entries or []

    @property
    def head(self) -> str:
        return self.entries[-1].hash if self.entries else GENESIS

    def append(self, payload: dict, recorded_at: str) -> Entry:
        payload = json.loads(json.dumps(payload))  # own copy; also rejects anything not storable as JSON
        seq, previous = (self.entries[-1].seq if self.entries else 0) + 1, self.head
        entry = Entry(seq, recorded_at, payload, previous, _digest(seq, recorded_at, payload, previous))
        self.entries.append(entry)
        return entry

    @staticmethod
    def unchanged(entry: Entry) -> bool:
        """Does this one entry still match its own hash? Works without the rest of the ledger."""
        return entry.hash == _digest(entry.seq, entry.recorded_at, entry.payload, entry.previous)

    def verify(self, expected_head: str | None = None) -> tuple[bool, str]:
        previous = GENESIS
        for i, e in enumerate(self.entries, 1):
            if e.seq != i or e.previous != previous or not self.unchanged(e):
                return False, f"chain breaks at entry {i}"
            previous = e.hash
        if expected_head and previous != expected_head:
            return False, "chain is consistent, but its head does not match the saved copy"
        return True, f"{len(self.entries)} entries verified"

    def dumps(self) -> str:
        return json.dumps([asdict(e) for e in self.entries], indent=2)

    @classmethod
    def loads(cls, text: str) -> Ledger:
        return cls([Entry(**e) for e in json.loads(text)])
