"""The calculation of a risk rating: no database, every step checkable by hand."""

import itertools
from copy import deepcopy

import pytest

from trusttrace.governance.model import Refused
from trusttrace.governance.risk.method import CONCLUSIONS, EXAMPLE, NATURES, Judged, Method, checked, rate

ONE = Method(1, EXAMPLE)
DEPARTMENTS = {"Technology Risk", "Information Security", "Payments"}
SAME = {"customers": 3, "money": 4, "law": 1, "operations": 2}


def judged(*pairs):
    return [Judged(f"control:c{i}", f"Control {i}", nature, said) for i, (nature, said) in enumerate(pairs)]


def test_same_risk_with_effective_failed_and_untested_controls():
    """Gap G-RSK-01: inherent and residual risk are separate, and each explains itself."""
    works, failed, unknown = (rate(ONE, 4, SAME, judged(("preventive", x))) for x in ("effective", "failed", "not-shown"))
    assert {x.inherent for x in (works, failed, unknown)} == {"high"}
    assert (works.residual, failed.residual, unknown.residual) == ("moderate", "high", "high")
    # Failed and untested lower nothing alike, but they are never described alike
    assert "it was shown not to work" in " ".join(failed.why) and "nobody has shown whether it works" in " ".join(unknown.why)
    assert "lowers the likelihood by 2" in " ".join(works.why) and "give moderate" in works.why[-1]


def test_two_methods_give_two_explained_results():
    """Gap G-RSK-02: the formula belongs to the bank, not to the program."""
    strict = Method(2, {**deepcopy(EXAMPLE), "lowers": {"effective": 1, "partly": 0}})
    controls = judged(("preventive", "effective"))
    first, second = rate(ONE, 4, SAME, controls), rate(strict, 4, SAME, controls)
    assert (first.residual, second.residual) == ("moderate", "high")
    assert "by 2" in " ".join(first.why) and "by 1" in " ".join(second.why)


def by_hand(body, likelihood, impact, controls):
    """Written separately from the program, so both would have to be wrong in the same way."""
    down = {"likelihood": [], "impact": []}
    for c in controls:
        down[body["axis"][c.nature]].append(body["lowers"].get(c.conclusion, 0))
    how = sum if body["combine"] == "sum" else max
    less = {k: min(body["most"], how(v)) if v else 0 for k, v in down.items()}
    return body["matrix"][max(0, likelihood - 1 - less["likelihood"])][max(0, impact - 1 - less["impact"])]


@pytest.mark.parametrize("combine", ["strongest", "sum"])
def test_every_combination_against_a_second_calculation(combine):
    method = Method(1, {**EXAMPLE, "combine": combine})
    kinds = list(itertools.product(NATURES, CONCLUSIONS))
    for likelihood, impact in itertools.product(range(1, 6), repeat=2):
        for pair in itertools.combinations_with_replacement(kinds, 2):
            controls = judged(*pair)
            got = rate(method, likelihood, dict.fromkeys(EXAMPLE["areas"], impact), controls)
            assert got.residual == by_hand(method.body, likelihood, impact, controls)
            assert not method.worse(got.residual, got.inherent)  # a control can never make a risk look bigger


def test_the_explanation_names_every_control_and_the_method_limit():
    method = Method(1, {**EXAMPLE, "combine": "sum", "most": 1})
    found = rate(method, 5, SAME, judged(("preventive", "effective"), ("preventive", "partly"), ("detective", "effective")))
    text = " ".join(found.why)
    assert all(f"Control {i}" in text for i in range(3)) and "add up, which gives 1" in text and "by 1 at most" in text
    assert "No control in operation" in " ".join(rate(ONE, 1, SAME, []).why)


def test_the_example_is_valid_and_an_unknown_rating_counts_as_the_worst():
    assert checked(deepcopy(EXAMPLE), DEPARTMENTS) == EXAMPLE
    assert ONE.worse("catastrophic", "critical")


def broken(**change):
    return {**deepcopy(EXAMPLE), **change}


FLIPPED = deepcopy(EXAMPLE["matrix"])
FLIPPED[4][4] = "low"


@pytest.mark.parametrize(("body", "says"), [
    (broken(matrix=FLIPPED), "never give a better rating"),
    (broken(matrix=EXAMPLE["matrix"][:4]), "one known rating for every pair"),
    (broken(matrix=[["low"] * 5] * 4 + [["low"] * 4 + ["terrible"]]), "one known rating"),
    (broken(likelihood=EXAMPLE["likelihood"][:2]), "3 to 7 levels"),
    (broken(likelihood=[EXAMPLE["likelihood"][0]] * 5), "the same name"),
    (broken(impact=[{"name": "", "meaning": "x"}] * 5), "a name and a meaning"),
    (broken(areas=[]), "1 to 8"), (broken(areas=["a", "a"]), "1 to 8"), (broken(ratings=["low"]), "2 to 6"),
    (broken(lowers={"effective": 1, "partly": 2}), "Failed or untested ones never do"),
    (broken(lowers={"effective": 2, "partly": 1, "failed": 1}), "Failed or untested ones never do"),
    (broken(lowers={"effective": True, "partly": 0}), "Failed or untested"),
    (broken(axis={"preventive": "likelihood"}), "whether they lower"), (broken(combine="average"), "add up"),
    (broken(most=0), "1 to 6"), (broken(appetite={}), "every category"),
    (broken(review_days={**EXAMPLE["review_days"], "low": 0}), "be looked at again"),
    (broken(escalate_days={"low": 3}), "be escalated"), (broken(escalate_to="Nobody"), "department that exists"),
    (broken(second_line=[]), "independent checks"), (broken(accept={}), "who may accept"),
    (broken(accept={**EXAMPLE["accept"], "high": {"by": ["Marketing"], "days": 3}}), "rated high"),
    (broken(accept={**EXAMPLE["accept"], "high": {"by": ["Technology Risk"], "days": 0}}), "rated high"),
    (broken(extra=1), "something unknown: extra"), ({k: v for k, v in EXAMPLE.items() if k != "most"}, "does not say: most"),
    (broken(ratings="low"), "2 to 6"), (broken(accept=[]), "who may accept"), (broken(lowers=3), "Failed or untested"),
    (broken(matrix=[[["low"]] * 5] * 5), "one known rating"), (broken(appetite=dict.fromkeys(EXAMPLE["appetite"], ["low"])),
                                                              "every category"),
])
def test_a_method_that_cannot_work_is_refused(body, says):
    with pytest.raises(Refused, match=says):
        checked(body, DEPARTMENTS)
