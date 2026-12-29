"""Saves a World as one snapshot and loads it back unchanged. Ground truth is never stored here."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import UTC, datetime

import sqlalchemy as sa

from ..domain import (
    AgentInstance,
    Approval,
    Change,
    Credential,
    Delegation,
    Dependency,
    Event,
    Grant,
    Node,
    Perm,
    Project,
    Step,
    Workflow,
    World,
)
from . import tables as t

# World attribute -> its table and record type
PARTS = {"grants": (t.grants, Grant), "delegations": (t.delegations, Delegation),
         "credentials": (t.credentials, Credential), "approvals": (t.approvals, Approval),
         "dependencies": (t.dependencies, Dependency), "workflows": (t.workflows, Workflow), "events": (t.events, Event),
         "projects": (t.projects, Project), "instances": (t.agent_instances, AgentInstance)}
CHANGE_PARTS = {"nodes": Node, **{name: PARTS[name][1] for name in (
    "grants", "delegations", "credentials", "approvals", "dependencies", "workflows")}}


class NoSnapshot(LookupError):
    pass


class AlteredSnapshot(RuntimeError):
    """The stored records no longer match their hash, so nothing may be concluded from them."""


def _perms(scope: Iterable[Perm]) -> list[list[str]]:
    return [list(p) for p in sorted(scope)]


def _to_row(record) -> dict:
    row = {f.name: getattr(record, f.name) for f in fields(record)}
    if "perm" in row:
        row["resource"], row["action"] = row.pop("perm")
    if "steps" in row:
        row["steps"] = [[s.principal, *s.perm] for s in record.steps]
    if isinstance(record, Project):
        row["change"] = _change_to_json(record.change)
        row["evidence"] = [list(e) for e in sorted(record.evidence)]
    elif "evidence" in row:
        row["evidence"] = list(record.evidence)
    for name in ("scope", "beyond_parent"):
        if name in row:
            row[name] = _perms(row[name])
    return row


def _change_to_json(change: Change) -> dict:
    def plain(row: dict) -> dict:
        return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in row.items()}

    return {"removes": sorted(change.removes),
            **{name: [plain(_to_row(r)) for r in getattr(change, name)] for name in CHANGE_PARTS}}


def _change_from_json(data: dict) -> Change:
    def times(kind: type, row: dict) -> dict:
        dates = {f.name for f in fields(kind) if "datetime" in str(f.type)}
        return {k: datetime.fromisoformat(v) if k in dates and v else v for k, v in row.items()}

    return Change(removes=frozenset(data["removes"]), **{
        name: tuple(_to_record(kind, times(kind, row)) for row in data[name]) for name, kind in CHANGE_PARTS.items()})


def _to_record(kind: type, row: dict):
    for extra in ("snapshot_id", "position"):
        row.pop(extra, None)
    if kind is Grant:
        row["perm"] = Perm(row.pop("resource"), row.pop("action"))
    if kind is Workflow:
        row["steps"] = tuple(Step(who, Perm(r, a)) for who, r, a in row["steps"])
    if kind is Dependency:
        row.pop("id", None)
    if kind is Project:
        row["change"] = _change_from_json(row["change"])
        row["evidence"] = frozenset((what, about) for what, about in row["evidence"])
    elif "evidence" in row:
        row["evidence"] = tuple(row["evidence"])
    for name in ("scope", "beyond_parent"):
        if name in row:
            row[name] = frozenset(Perm(r, a) for r, a in row[name])
    return kind(**row)


def content_hash(world: World) -> str:
    """One hash over every record. Empty fields are left out, so adding an optional field later changes no old hash."""
    def plain(value: object) -> str:
        if isinstance(value, datetime):
            return value.astimezone(UTC).isoformat()
        raise TypeError(f"cannot hash {type(value).__name__}")

    parts = {name: [{k: v for k, v in _to_row(r).items() if v not in (None, "", [])} for r in records]
             for name, records in (("nodes", world.nodes.values()), *((n, getattr(world, n)) for n in PARTS)) if records}
    body = json.dumps([world.now, parts], sort_keys=True, separators=(",", ":"), default=plain)
    return hashlib.sha256(body.encode()).hexdigest()


def save_world(conn: sa.Connection, world: World, label: str) -> int:
    if world.denied or world.gated or world.disabled:
        raise ValueError("this world was changed by a simulation and must not be stored as fact")
    snapshot = conn.execute(sa.insert(t.snapshots).values(
        label=label, as_of=world.now, created_at=datetime.now(UTC), content_hash=content_hash(world))).inserted_primary_key[0]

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
    """The latest state of the company, which is not always the one stored last: earlier states can be added afterwards."""
    rows = list_snapshots(conn)
    if not rows:
        raise NoSnapshot("the database holds no company yet. Run: python -m trusttrace.manage seed")
    return rows[0]


def list_snapshots(conn: sa.Connection) -> list[sa.Row]:
    """Latest state first. If two describe the same moment, the one stored later counts as the correction."""
    return list(conn.execute(sa.select(t.snapshots).order_by(t.snapshots.c.as_of.desc(), t.snapshots.c.id.desc())))


def load_world(conn: sa.Connection, snapshot_id: int) -> World:
    now = conn.scalar(sa.select(t.snapshots.c.as_of).where(t.snapshots.c.id == snapshot_id))
    if now is None:
        raise NoSnapshot(f"no snapshot {snapshot_id}")

    def read(table: sa.Table, kind: type) -> tuple:
        found = conn.execute(sa.select(table).where(table.c.snapshot_id == snapshot_id).order_by(table.c.position))
        return tuple(_to_record(kind, dict(r)) for r in found.mappings())

    return World(now=now, nodes={n.id: n for n in read(t.nodes, Node)},
                 **{name: read(table, kind) for name, (table, kind) in PARTS.items()})


@dataclass(frozen=True)
class SnapshotCheck:
    label: str
    intact: bool | None  # None: there is no hash to compare with
    message: str


def check_world(row: sa.Row, world: World) -> SnapshotCheck:
    if row.content_hash is None:
        return SnapshotCheck(row.label, None, "cannot be checked: it was stored before hashes were kept")
    if content_hash(world) == row.content_hash:
        return SnapshotCheck(row.label, True, "matches its hash")
    return SnapshotCheck(row.label, False, "ALTERED: the records do not match the hash made when they were stored")


def check_snapshots(conn: sa.Connection) -> list[SnapshotCheck]:
    """Reads every stored record again. An edit that broke a record completely counts as altered too."""
    out = []
    for row in list_snapshots(conn):
        try:
            out.append(check_world(row, load_world(conn, row.id)))
        except (TypeError, ValueError, KeyError):
            out.append(SnapshotCheck(row.label, False, "ALTERED: a record cannot even be read any more"))
    return out
