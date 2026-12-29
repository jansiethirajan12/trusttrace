import pytest

from trusttrace.config import Config
from trusttrace.research.approaches import ALL, ALWAYS, Graph, Static, Temporal
from trusttrace.research.datasets import make_case

CFG = Config()


@pytest.fixture(scope="module")
def case():
    return make_case("random", 1001)


def test_the_simple_rules_cannot_follow_a_delegation(case):
    static, graph = Static(case.seen, CFG), Graph(case.seen, CFG)
    (who, perm), chain = next(iter(case.truth.lineage.items()))
    assert static.lineage(who, perm) is None and graph.lineage(who, perm) == chain


def test_all_three_get_the_plain_rules(case):
    """Otherwise the comparison could be won by a rule that anyone could add to a fixed list."""
    for make in ALL:
        scores = make(case.seen, CFG).scores()
        for who in ("wl:batch-runner-03", "svc:legacy-billing", "int:supplynet-feed", "agent:ledger-sweeper"):
            assert scores[who] == ALWAYS, (make.name, who)


def test_each_approach_adds_links_to_the_one_before(case):
    a, b, c = (make(case.seen, CFG).links() for make in (Static, Graph, Temporal))
    assert a < b < c
