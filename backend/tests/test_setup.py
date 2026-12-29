from trusttrace.db.companies import list_snapshots
from trusttrace.manage import setup


def test_setup_can_run_at_every_start(empty_db):
    assert "Stored" in setup(empty_db)
    assert setup(empty_db) == "Database is ready"
    with empty_db.connect() as conn:
        assert len(list_snapshots(conn)) == 1
