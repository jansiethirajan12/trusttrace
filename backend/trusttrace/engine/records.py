"""Every record that evidence may point to, by its id. If an id is not in here, nobody could check it."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from ..domain import World

WHEN = ("ts", "granted_at", "created_at", "started_at", "since", "go_live")  # the date field of each kind of record


def source_records(world: World) -> dict[str, tuple[str, object]]:
    """id -> (what kind of record it is, the record). `world` is what discovery returned, so observed facts are included."""
    groups = (("event", world.events), ("grant", world.grants), ("delegation", world.delegations),
              ("approval", world.approvals), ("credential", world.credentials), ("dependency", world.dependencies),
              ("running copy", world.instances), ("registry entry", world.nodes.values()),
              ("planned project", world.projects))
    return {r.id: (kind, r) for kind, group in groups for r in group}


@dataclass(frozen=True)
class Moment:
    at: datetime
    record: str
    kind: str
    text: str


def _sentence(kind: str, r) -> str:
    match kind:
        case "event":
            by = f" as {r.instance}" if r.instance else ""
            return f"{r.actor}{by}: {r.type.replace('.', ' ')}, {r.action} on {r.target}{'' if r.success else ' (refused)'}"
        case "grant":
            end = f", ended {r.ended_at:%Y-%m-%d}" if r.ended_at else ""
            return f"{r.principal} received {r.perm}{'' if r.basis == 'declared' else ' (not on record, seen in use)'}{end}"
        case "delegation":
            what = "everything it has" if r.mode == "passthrough" else ", ".join(sorted(map(str, r.scope))) or "nothing"
            return f"{r.parent} passed {what} on to {r.child}"
        case "approval":
            end = f" until {r.expires_at:%Y-%m-%d}" if r.expires_at else ""
            return f"{r.approver} approved {', '.join(sorted(map(str, r.scope)))} for {r.subject}{end}"
        case "credential":
            return f"credential of {r.subject} was created"
        case "running copy":
            return f"a copy of {r.agent} started on {r.host}"
        case "dependency":
            return f"{r.source} began to depend on {r.target}"
        case "registry entry":
            return f"{r.id} was {'registered' if r.registered else 'first seen'}"
        case _:
            return f"{r.id} is planned"


def story(world: World, ids: Iterable[str]) -> list[Moment]:
    """The cited records as a story, oldest first."""
    records, out = source_records(world), []
    for id in ids:
        kind, r = records[id]
        out.append(Moment(next(getattr(r, f) for f in WHEN if hasattr(r, f)), id, kind, _sentence(kind, r)))
    return sorted(out, key=lambda m: (m.at, m.record))
