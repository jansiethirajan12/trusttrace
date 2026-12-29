"""Runs the engines once per snapshot and keeps the result. Snapshots never change, so it can never be out of date."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import fields
from threading import Lock

import sqlalchemy as sa
from fastapi import HTTPException, Request

from ..config import Config
from ..db.companies import AlteredSnapshot, NoSnapshot, check_world, latest_snapshot, list_snapshots, load_world
from ..domain import Perm, World
from ..engine.authority import effective_authority
from ..engine.change import ChangeLab
from ..engine.debt import build_debt, risky_combinations
from ..engine.detections import detect
from ..engine.discovery import discover
from ..engine.drift import collect_signals
from ..engine.history import drift_history
from ..engine.records import source_records
from ..ledger.package import cited, digest
from ..tracing import step

Policy = Callable[[dict], list] | None


class Analysis:
    def __init__(self, world: World, label: str, cfg: Config, policy: Policy = None, content_hash: str | None = None):
        self.label, self.cfg, self.content_hash = label, cfg, content_hash
        self.found = discover(world, cfg)
        self.world = self.found.world  # the registry plus what the logs revealed
        self.authority = effective_authority(self.world)
        self.signals = collect_signals(self.found, cfg)
        first = min((e.ts for e in world.events), default=world.now)
        self.stories = {i: drift_history(i, s, first, world.now, cfg) for i, s in self.signals.items()}
        self.debt = build_debt(self.found, self.signals, cfg)
        self.combinations = risky_combinations(self.world, self.debt, cfg)
        self.detections = detect(self.found, cfg, self.authority)
        self.changes = ChangeLab(self.world, cfg, policy)
        self.records = source_records(self.world)

    def identity(self, id: str) -> str:
        node = self.world.nodes.get(id)
        if node is None or not node.is_identity:
            raise HTTPException(404, f"no identity called {id}")
        return id

    def source_record(self, id: str) -> dict | None:
        """One log line or registry entry, exactly as stored."""
        if id not in self.records:
            return None
        kind, record = self.records[id]
        hidden = {"change", "evidence"} if kind == "planned project" else set()  # the plan itself has its own screen

        def plain(value):
            if isinstance(value, Perm):
                return str(value)
            return sorted(str(v) for v in value) if isinstance(value, frozenset) else value

        return {"kind": kind, "id": id, **{
            f.name: plain(getattr(record, f.name)) for f in fields(record) if f.name not in hidden}}

    def seal(self, finding: dict, by: str) -> dict:
        """What goes into the ledger: the finding, and a hash of every record it cites, so those are covered as well."""
        return {"finding": finding, "snapshot": self.label, "snapshot_hash": self.content_hash, "recorded_by": by,
                "evidence_hashes": {i: digest(r) for i in cited(finding) if (r := self.source_record(i))}}


class AnalysisStore:
    KEEP = 4  # enough to compare two states without forgetting the one everybody looks at

    def __init__(self, db: sa.Engine, cfg: Config, policy: Policy = None):
        self.db, self.cfg, self.policy, self._lock = db, cfg, policy, Lock()
        self._done: OrderedDict[int, Analysis] = OrderedDict()

    def latest(self) -> Analysis:
        with self.db.connect() as conn:
            return self._analysis(conn, latest_snapshot(conn))

    def named(self, label: str) -> Analysis:
        with self.db.connect() as conn:
            row = next((s for s in list_snapshots(conn) if s.label == label), None)
            if row is None:
                raise NoSnapshot(f"no snapshot called {label}")
            return self._analysis(conn, row)

    def _analysis(self, conn: sa.Connection, row: sa.Row) -> Analysis:
        with self._lock:  # if many ask at once, only the first one does the work
            if row.id not in self._done:
                with step("load snapshot"):
                    world = load_world(conn, row.id)
                    if (check := check_world(row, world)).intact is False:
                        raise AlteredSnapshot(f"{check.label}: {check.message}. Nothing is calculated from it")
                with step("analyse company", items=len(world.nodes), events=len(world.events)):
                    self._done[row.id] = Analysis(world, row.label, self.cfg, self.policy, row.content_hash)
            self._done.move_to_end(row.id)
            while len(self._done) > self.KEEP:
                self._done.popitem(last=False)
            return self._done[row.id]


def current(request: Request) -> Analysis:
    return request.app.state.analyses.latest()
