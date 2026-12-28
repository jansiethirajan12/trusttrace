"""Saves a World as one snapshot and loads it back unchanged. Ground truth is never stored here."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import fields
from datetime import UTC, datetime

import sqlalchemy as sa

from ..domain import Approval, Credential, Delegation, Dependency, Event, Grant, Node, Perm, Step, Workflow, World
from . import tables as t

# World attribute -> its table and record type
PARTS = {"grants": (t.grants, Grant), "delegations": (t.delegations, Delegation),
         "credentials": (t.credentials, Credential), "approvals": (t.approvals, Approval),
         "dependencies": (t.dependencies, Dependency), "workflows": (t.workflows, Workflow), "events": (t.events, Event)}


class NoSnapshot(LookupError):
    pass


def _perms(scope: Iterable[Perm]) -> list[list[str]]:
    return [list(p) for p in sorted(scope)]


def _to_row(record) -> dict:
    row = {f.name: getattr(record, f.name) for f in fields(record)}
    if "perm" in row:
        row["resource"], row["action"] = row.pop("perm")
    if "steps" in row:
        row["steps"] = [[s.principal, *s.perm] for s in record.steps]
    if "evidence" in row:
        row["evidence"] = list(record.evidence)
    for name in ("scope", "beyond_parent"):
        if name in row:
            row[name] = _perms(row[name])
    return row


def _to_record(kind: type, row: dict):
    for extra in ("snapshot_id", "position"):
        del row[extra]
    if kind is Grant:
        row["perm"] = Perm(row.pop("resource"), row.pop("action"))
    if kind is Workflow:
        row["steps"] = tuple(Step(who, Perm(r, a)) for who, r, a in row["steps"])
    if kind is Dependency:
        del row["id"]
    if "evidence" in row:
        row["evidence"] = tuple(row["evidence"])
    for name in ("scope", "beyond_parent"):
        if name in row:
            row[name] = frozenset(Perm(r, a) for r, a in row[name])
    return kind(**row)


def save_world(conn: sa.Connection, world: World, label: str) -> int:
    if world.denied or world.gated or world.disabled:
        raise ValueError("this world was changed by a simulation and must not be stored as fact")
    snapshot = conn.execute(sa.insert(t.snapshots).values(
        label=label, as_of=world.now, created_at=datetime.now(UTC))).inserted_primary_key[0]

    def rows(records) -> list[dict]:
        return [{"id": str(i), **_to_row(r), "snapshot_id": snapshot, "position": i} for i, r in enumerate(records)]

    # Nodes can point at each other (an app at the account it runs as), so links are filled in afterwards
    node_rows, links = rows(world.nodes.values()), ("owner", "runs_as", "vendor")
    conn.execute(sa.insert(t.nodes), [{**r, **dict.fromkeys(links)} for r in node_rows])
    linked = [{"n": r["id"], **{f"new_{k}": r[k] for k in links}} for r in node_rows if any(r[k] for k in links)]
    if linked:
        conn.execute(sa.update(t.nodes)
                     .where(t.nodes.c.snapshot_id == snapshot, t.nodes.c.id == sa.bindparam("n"))
                     .values({k: sa.bindparam(f"new_{k}") for k in links}), linked)
    for name, (table, _) in PARTS.items():
        if data := rows(getattr(world, name)):
            conn.execute(sa.insert(table), data)
    return snapshot


def latest_snapshot(conn: sa.Connection) -> sa.Row:
    row = conn.execute(sa.select(t.snapshots).order_by(t.snapshots.c.id.desc()).limit(1)).first()
    if row is None:
        raise NoSnapshot("the database holds no company yet. Run: python -m trusttrace.manage seed")
    return row


def load_world(conn: sa.Connection, snapshot_id: int) -> World:
    now = conn.scalar(sa.select(t.snapshots.c.as_of).where(t.snapshots.c.id == snapshot_id))
    if now is None:
        raise NoSnapshot(f"no snapshot {snapshot_id}")

    def read(table: sa.Table, kind: type) -> tuple:
        found = conn.execute(sa.select(table).where(table.c.snapshot_id == snapshot_id).order_by(table.c.position))
        return tuple(_to_record(kind, dict(r)) for r in found.mappings())

    return World(now=now, nodes={n.id: n for n in read(t.nodes, Node)},
                 **{name: read(table, kind) for name, (table, kind) in PARTS.items()})
