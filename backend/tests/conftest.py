from datetime import date

import pytest
from apitools import Api
from dbtools import POSTGRES, empty_database

from trusttrace.db.engine import migrate
from trusttrace.engine.discovery import discover
from trusttrace.engine.remediation import ContainmentLab
from trusttrace.manage import add_bank, seed
from trusttrace.synth.generator import generate

needs_postgres = pytest.mark.skipif(not POSTGRES, reason="set TRUSTTRACE_TEST_POSTGRES to test on PostgreSQL")


@pytest.fixture(scope="session", params=[1, 7, 42], ids=lambda s: f"seed{s}")
def company(request):
    """Every test using this runs on three different companies, so nothing depends on one lucky seed."""
    world, truth = generate(request.param)
    return world, truth, discover(world)


@pytest.fixture(scope="session")
def lab(company):
    return ContainmentLab(company[2].world, "agent:ledger-sweeper")


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=needs_postgres)])
def empty_db(request, tmp_path):
    with empty_database(request.param, tmp_path) as engine:
        yield engine


@pytest.fixture
def db(empty_db):
    migrate(empty_db)
    return empty_db


@pytest.fixture
def api(db):
    made = Api(db.url.render_as_string(hide_password=False))
    yield made
    made.db.dispose()


@pytest.fixture(scope="module", params=["sqlite", pytest.param("postgres", marks=needs_postgres)])
def running(request, tmp_path_factory):
    """The API with the seed 7 company stored, as it is today and as it was on 1 September.

    Shared by a module: these tests must not disable users.
    """
    with empty_database(request.param, tmp_path_factory.mktemp("db")) as engine:
        migrate(engine)
        seed(engine, 7)
        seed(engine, 7, day=date(2026, 9, 1))
        add_bank(engine)
        made = Api(engine.url.render_as_string(hide_password=False))
        yield made
        made.db.dispose()
