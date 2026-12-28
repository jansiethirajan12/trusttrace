from dataclasses import replace

from trusttrace.db.companies import latest_snapshot, load_world, save_world
from trusttrace.db.engine import migrate
from trusttrace.manage import seed


def test_older_snapshots_keep_working_after_the_upgrade(empty_db, company):
    """Someone who stored a company before this phase must be able to upgrade without losing it."""
    migrate(empty_db, "0003")
    old = replace(company[0], projects=())
    with empty_db.begin() as conn:
        snapshot = save_world(conn, old, "stored before projects existed")
    migrate(empty_db)
    with empty_db.connect() as conn:
        assert load_world(conn, snapshot) == old


def test_company_can_be_stored_again_under_a_new_label(db):
    seed(db, 7)
    seed(db, 7, "after the upgrade")
    with db.connect() as conn:
        assert latest_snapshot(conn).label == "after the upgrade"
