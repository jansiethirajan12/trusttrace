"""Guards the stored results. Rerun the experiments whenever the first test fails:

    python -m trusttrace.research.run
    python -m trusttrace.research.report
"""

import json

import pytest

from trusttrace.research import protocol
from trusttrace.research.report import FILE as REPORT
from trusttrace.research.report import render
from trusttrace.research.results import fingerprint, read_results
from trusttrace.research.run import judge, measure_company
from trusttrace.research.statistics import summary


@pytest.fixture(scope="module")
def stored():
    return read_results()


def test_the_results_belong_to_the_present_code(stored):
    assert stored["fingerprint"] == fingerprint()


def test_every_company_was_measured(stored):
    assert stored["setup"]["test_seeds"] == list(protocol.TEST_SEEDS)
    for groups in stored["companies"].values():
        for names in groups.values():
            assert all(len(v) == len(protocol.TEST_SEEDS) for ms in names.values() for v in ms.values())


@pytest.mark.parametrize("dataset", protocol.DATASETS)
def test_measuring_a_company_again_gives_the_stored_numbers(stored, dataset):
    """One company per dataset is repeated here. `python -m trusttrace.research.run --check` repeats all of them."""
    again = measure_company((dataset, 1, stored["setup"]["alert_lines"][dataset], None))
    for group, names in stored["companies"][dataset].items():
        for name, measures in names.items():
            for m, values in measures.items():
                now = again[group][name][m]
                assert (None if now is None else round(now, 4)) == values[0], (dataset, name, m)


def test_averages_and_verdicts_follow_from_the_single_companies(stored):
    for d, groups in stored["companies"].items():
        for g, names in groups.items():
            for name, ms in names.items():
                assert {m: summary(v) for m, v in ms.items()} == stored["summary"][d][g][name]
    assert json.loads(json.dumps(judge(stored["companies"]))) == stored["hypotheses"]


@pytest.mark.skipif(not REPORT.parent.exists(), reason="the documents are not in this copy of the project")
def test_the_published_tables_match_the_results(stored):
    assert REPORT.read_text(encoding="utf-8") == render(stored)


@pytest.mark.skipif(not REPORT.exists(), reason="the documents are not in this copy of the project")
def test_the_research_summary_quotes_the_results(stored):
    """The summary is written by hand, so its table could say something that was never measured."""
    data = stored["summary"]["random"]
    ways, fixes = data["approaches"], data["containment"]
    simple, ours = ways["static"], ways["temporal"]
    table = [[c.strip() for c in line.split("|")[2:5]] for line in
             (REPORT.parent / "summary.md").read_text(encoding="utf-8").splitlines() if line.startswith("| ")][1:]

    def row(label, a, b, percent=True):
        return [label, *(f"{100 * x['mean']:.1f}%" if percent else f"{x['mean']:.1f}" for x in (a, b))]

    assert table == [
        row("Hidden links found", simple["links_recall"], ours["links_recall"]),
        row("Reported links that are real", simple["links_precision"], ours["links_precision"]),
        row("Inflated identities found", simple["inflation_recall"], ours["inflation_recall"]),
        row("Days until the alert, slow accumulation", simple["gradual_delay_days"], ours["gradual_delay_days"], False),
        row("Pieces of work stopped", fixes["disable"]["work_stopped"], fixes["recommended"]["work_stopped"], False),
        row("Exposure removed", fixes["disable"]["reduction"], fixes["recommended"]["reduction"])]
    assert [h["verdict"] for h in stored["hypotheses"]] == ["supported", "supported", "not supported", "supported"]
