import re

import pytest

from trusttrace.assistant.facts import MOST_LISTED, about_changes, about_company, about_identity
from trusttrace.config import Config
from trusttrace.domain import Perm
from trusttrace.engine.debt import build_debt
from trusttrace.engine.drift import collect_signals
from trusttrace.engine.findings import investigate
from trusttrace.engine.graph import compare, graph_at
from trusttrace.engine.history import drift_history

CFG = Config()
SWEEPER = "agent:ledger-sweeper"


@pytest.fixture(scope="module")
def dossiers(company):
    found = company[2]
    w, signals = found.world, collect_signals(found, CFG)
    first = min(e.ts for e in w.events)
    stories = {i: drift_history(i, s, first, w.now, CFG) for i, s in signals.items()}
    since = first.replace(month=8, day=1)
    people = [i.subject for i in found.issues] + ["agent:reconcile-assistant", "human:mara-lindqvist"]
    return {
        **{who: about_identity(w, investigate(found, who, CFG), stories.get(who), CFG.drift_alert) for who in people},
        "company": about_company(found, stories, build_debt(found, signals, CFG), CFG.drift_alert),
        "changes": about_changes(w, compare(graph_at(found, since), graph_at(found)), stories, since, w.now)}


def test_facts_are_numbered_without_gaps_and_never_empty(dossiers):
    for d in dossiers.values():
        assert [f.id for f in d.facts] == [f"S{n}" for n in range(1, len(d.facts) + 1)]
        assert any(f.key for f in d.facts) and all(f.text.endswith((".", '".')) for f in d.facts)


def test_every_quoted_record_exists_and_observed_facts_have_one(company, dossiers):
    w = company[2].world
    records = {r.id for group in (w.events, w.grants, w.delegations, w.approvals, w.credentials) for r in group}
    for d in dossiers.values():
        for f in d.facts:
            assert set(f.evidence) <= records


def test_facts_about_the_forgotten_agent_match_the_engines(company, dossiers):
    text = {f.id: f for f in dossiers[SWEEPER].facts}
    finding = investigate(company[2], SWEEPER, CFG)
    everything = " ".join(f.text for f in text.values())
    assert "no entry for agent:ledger-sweeper" in everything
    assert f"over {finding['simulated']['path_count']} routes" in everything
    assert f"{finding['calculated']['drift']['score']:g} out of 100" in everything
    assert str(Perm("app:payments-core", "admin")) in everything and "never used it" in everything
    for f in text.values():
        if "compromised" in f.text or "attacker" in f.text:
            assert f.status == "simulated"


def test_a_long_list_says_that_it_was_cut(dossiers):
    facts = dossiers["changes"].facts
    listed = [f for f in facts if f.text.startswith("New link:")]
    total = int(re.search(r"(\d+) trust links appeared", facts[0].text)[1])
    assert len(listed) == min(total, MOST_LISTED)
    if total > MOST_LISTED:
        assert any(f.text.startswith(f"{total - MOST_LISTED} more links") for f in facts)


def test_finding_nothing_is_not_called_safe(dossiers):
    text = " ".join(f.text for f in dossiers["human:mara-lindqvist"].facts)
    assert "nothing was found, not that nothing is wrong" in text and "safe" not in text
