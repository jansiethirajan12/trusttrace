import pytest

from trusttrace.engine.discovery import discover
from trusttrace.engine.remediation import ContainmentLab
from trusttrace.synth.generator import generate


@pytest.fixture(scope="session", params=[1, 7, 42], ids=lambda s: f"seed{s}")
def company(request):
    """Every test using this runs on three different companies, so nothing depends on one lucky seed."""
    world, truth = generate(request.param)
    return world, truth, discover(world)


@pytest.fixture(scope="session")
def lab(company):
    return ContainmentLab(company[2].world, "agent:ledger-sweeper")
