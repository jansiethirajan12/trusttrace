"""Gives each test its own empty database.

SQLite always runs. PostgreSQL runs too when TRUSTTRACE_TEST_POSTGRES holds a URL; each test then gets a
schema of its own, and only that schema is removed afterwards.
"""

import os
import uuid
from contextlib import contextmanager

import sqlalchemy as sa

from trusttrace.db.engine import connect

POSTGRES = os.environ.get("TRUSTTRACE_TEST_POSTGRES", "")


@contextmanager
def empty_database(kind: str, folder):
    if kind == "sqlite":
        engine = connect(f"sqlite:///{(folder / f'{uuid.uuid4().hex}.db').as_posix()}")
        yield engine
        engine.dispose()
        return
    schema = f"test_{uuid.uuid4().hex}"
    admin = connect(POSTGRES)
    with admin.begin() as conn:
        conn.execute(sa.text(f"CREATE SCHEMA {schema}"))
    engine = connect(sa.make_url(POSTGRES).update_query_dict({"options": f"-csearch_path={schema}"}))
    try:
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(sa.text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()
