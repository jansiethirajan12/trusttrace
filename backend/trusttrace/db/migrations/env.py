"""Alembic runs this file. The connection is handed over by trusttrace.db.engine.migrate."""

from alembic import context

from trusttrace.db.tables import metadata

context.configure(connection=context.config.attributes["connection"], target_metadata=metadata)
with context.begin_transaction():
    context.run_migrations()
