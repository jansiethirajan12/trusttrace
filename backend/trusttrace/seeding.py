"""Stores the fictional company. The only place where the generator and the database meet."""

from __future__ import annotations

from datetime import UTC, date, datetime, time

import sqlalchemy as sa

from .db.companies import save_world
from .domain import World
from .research.datasets import as_of
from .synth.generator import generate


class SeedError(ValueError):
    pass


def store_company(engine: sa.Engine, number: int, label: str | None = None, day: date | None = None) -> tuple[str, World]:
    world, _ = generate(number)  # the ground truth is dropped here on purpose: it must never reach the database
    label = label or f"halden-freight-seed-{number}" + (f"-{day}" if day else "")
    if day:
        end = datetime.combine(day, time.max, UTC)
        first = min(e.ts for e in world.events)
        if not first <= end < world.now:
            raise SeedError(f"--as-of must be from {first:%Y-%m-%d} up to the day before {world.now:%Y-%m-%d}")
        world = as_of(world, end)
    with engine.begin() as conn:
        save_world(conn, world, label)
    return label, world


def seed(engine: sa.Engine, number: int, label: str | None = None, day: date | None = None) -> str:
    label, world = store_company(engine, number, label, day)
    return f"Stored {label}: {len(world.nodes)} registered items, {len(world.events)} events"
