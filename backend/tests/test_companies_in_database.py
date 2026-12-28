from dataclasses import replace
from datetime import datetime

import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from trusttrace.db import tables as t
from trusttrace.db.companies import NoSnapshot, latest_snapshot, load_world, save_world
from trusttrace.db.engine import migrate
from trusttrace.domain import Perm
from trusttrace.engine.discovery import discover


def test_company_comes_back_exactly_the_same(db, company):
    world, _, found = company
    with db.begin() as conn:
        snapshot = save_world(conn, world, "first")
    with db.connect() as conn:
        loaded = load_world(conn, snapshot)
    assert loaded == world
    assert list(loaded.nodes) == list(world.nodes)
    assert discover(loaded) == found  # so every engine gives the same answer


def test_migrations_build_exactly_the_tables_the_code_expects(db):
    with db.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), t.metadata) == []


def test_migrations_can_be_undone_and_repeated(db):
    migrate(db)  # already up to date: nothing happens
    migrate(db, "base")
    assert set(sa.inspect(db).get_table_names()) <= {"alembic_version"}
    migrate(db)
    assert "nodes" in sa.inspect(db).get_table_names()


def test_permission_for_an_unknown_identity_is_rejected(db, company):
    world = company[0]
    ghost = replace(world.grants[0], id="ghost", principal="svc:does-not-exist")
    with pytest.raises(sa.exc.IntegrityError), db.begin() as conn:
        save_world(conn, replace(world, grants=(*world.grants, ghost)), "broken")
    with db.connect() as conn:  # the failed save left nothing behind
        assert conn.scalar(sa.select(sa.func.count()).select_from(t.nodes)) == 0


def test_events_from_unknown_identities_are_kept(db, company):
    world = company[0]
    strangers = {e.actor for e in world.events} - set(world.nodes)
    assert strangers
    with db.begin() as conn:
        save_world(conn, world, "first")
        stored = set(conn.scalars(sa.select(t.events.c.actor)))
    assert strangers <= stored


def test_simulated_world_cannot_be_stored_as_fact(db, company):
    changed = replace(company[0], denied=frozenset({("svc:x", Perm("app:y", "read"))}))
    with pytest.raises(ValueError, match="simulation"), db.begin() as conn:
        save_world(conn, changed, "fake")


def test_latest_snapshot_and_unique_labels(db, company):
    with pytest.raises(NoSnapshot), db.connect() as conn:
        latest_snapshot(conn)
    with db.begin() as conn:
        save_world(conn, company[0], "first")
        save_world(conn, company[0], "second")
        assert latest_snapshot(conn).label == "second"
    with pytest.raises(sa.exc.IntegrityError), db.begin() as conn:
        save_world(conn, company[0], "second")


def test_time_without_a_zone_is_refused(db):
    with pytest.raises(sa.exc.StatementError, match="time zone"), db.begin() as conn:
        conn.execute(sa.insert(t.snapshots).values(label="x", as_of=datetime(2026, 1, 1), created_at=datetime(2026, 1, 1)))
