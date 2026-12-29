from dataclasses import replace

from trusttrace.db.companies import check_snapshots, latest_snapshot, load_world, save_world
from trusttrace.db.engine import migrate
from trusttrace.engine.discovery import discover
from trusttrace.manage import seed


def test_projects_cover_every_kind_of_change(company):
    world, truth, _ = company
    assert {p.kind for p in world.projects} == {
        "application", "integration", "ai-agent", "cloud-migration", "permission-change"}
    assert {p.id for p in world.projects} == set(truth.project_verdict) == set(truth.project_problems)
    assert set(truth.project_verdict.values()) == {"ready", "evidence needed", "not ready"}


def test_a_plan_is_not_part_of_the_company_yet(company):
    world, _, found = company
    for p in world.projects:
        assert not {n.id for n in p.change.nodes} & set(world.nodes)
        assert p.go_live > world.now
    without = discover(replace(world, projects=()))
    assert (without.relationships, without.issues) == (found.relationships, found.issues)


def test_removals_point_at_real_records(company):
    world = company[0]
    records = {r.id for r in (*world.grants, *world.delegations, *world.credentials)}
    assert all(p.change.removes <= records for p in world.projects)


def test_older_snapshots_keep_working_after_the_upgrade(empty_db, company):
    """Someone who stored a company before a later phase must be able to upgrade without losing it."""
    migrate(empty_db)
    with empty_db.begin() as conn:
        snapshot = save_world(conn, company[0], "stored long ago")
    migrate(empty_db, "0003", undo=True)  # takes away everything that did not exist yet
    migrate(empty_db)
    old = replace(company[0], projects=(), instances=(), events=tuple(
        replace(e, instance=None, old_value=None) for e in company[0].events))
    with empty_db.connect() as conn:
        assert load_world(conn, snapshot) == old
        assert [c.intact for c in check_snapshots(conn)] == [None]  # admitted, not guessed


def test_company_can_be_stored_again_under_a_new_label(db):
    seed(db, 7)
    seed(db, 7, "after the upgrade")
    with db.connect() as conn:
        assert latest_snapshot(conn).label == "after the upgrade"
