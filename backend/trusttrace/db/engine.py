"""Opens the database and applies migrations."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import Engine, create_engine, event


def connect(url: str) -> Engine:
    """PostgreSQL is the real database. SQLite also works, so most tests need no server."""
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)  # keep values out of error messages
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def enforce_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")  # SQLite ignores them unless asked

        @event.listens_for(engine, "savepoint")
        def start_first(conn, _name):
            """Python starts a transaction only at the first change. A savepoint before that would be a transaction of its
            own, and stay stored even if the rest is refused."""
            if not conn.connection.in_transaction:
                conn.exec_driver_sql("BEGIN")
    return engine


def migrate(engine: Engine, revision: str = "head", undo: bool = False) -> None:
    """A migration is a numbered, repeatable change to the table structure. This applies the missing ones."""
    config = AlembicConfig()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations").replace("%", "%%"))
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        if undo or revision == "base":
            command.downgrade(config, revision)
        else:
            command.upgrade(config, revision)
