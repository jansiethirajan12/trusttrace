"""Alembic runs this file. The connection is handed over by trusttrace.db.engine.migrate."""

from alembic import context

import trusttrace.governance.access.tables  # noqa: F401
import trusttrace.governance.applications.tables  # noqa: F401
import trusttrace.governance.controls.tables  # noqa: F401
import trusttrace.governance.risk.tables  # noqa: F401
import trusttrace.governance.tables  # noqa: F401  (adds its tables to the same description)
from trusttrace.db.tables import metadata

context.configure(connection=context.config.attributes["connection"], target_metadata=metadata)
with context.begin_transaction():
    context.run_migrations()
