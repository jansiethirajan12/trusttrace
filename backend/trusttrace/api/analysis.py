"""Runs the engines once per snapshot and keeps the result. Snapshots never change, so it can never be out of date."""

from __future__ import annotations

from collections import OrderedDict
from threading import Lock

import sqlalchemy as sa
from fastapi import HTTPException, Request

from ..config import Config
from ..db.companies import NoSnapshot, latest_snapshot, list_snapshots, load_world
from ..domain import World
from ..engine.authority import effective_authority
from ..engine.change import ChangeLab
from ..engine.debt import build_debt
from ..engine.discovery import discover
from ..engine.drift import collect_signals
from ..engine.history import drift_history


class Analysis:
    def __init__(self, world: World, label: str, cfg: Config):
        self.label, self.cfg = label, cfg
        self.found = discover(world, cfg)
        self.world = self.found.world  # the registry plus what the logs revealed
        self.authority = effective_authority(self.world)
        self.signals = collect_signals(self.found, cfg)
        first = min((e.ts for e in world.events), default=world.now)
        self.stories = {i: drift_history(i, s, first, world.now, cfg) for i, s in self.signals.items()}
        self.debt = build_debt(self.found, self.signals, cfg)
        self.changes = ChangeLab(self.world, cfg)
        self.records = {r.id: (kind, r) for kind, group in (
            ("event", world.events), ("grant", self.world.grants), ("delegation", self.world.delegations),
            ("approval", world.approvals), ("credential", world.credentials)) for r in group}

    def identity(self, id: str) -> str:
        node = self.world.nodes.get(id)
        if node is None or not node.is_identity:
            raise HTTPException(404, f"no identity called {id}")
        return id


class AnalysisStore:
    KEEP = 4  # enough to compare two states without forgetting the one everybody looks at

    def __init__(self, db: sa.Engine, cfg: Config):
        self.db, self.cfg, self._lock = db, cfg, Lock()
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
                self._done[row.id] = Analysis(load_world(conn, row.id), row.label, self.cfg)
            self._done.move_to_end(row.id)
            while len(self._done) > self.KEEP:
                self._done.popitem(last=False)
            return self._done[row.id]


def current(request: Request) -> Analysis:
    return request.app.state.analyses.latest()
