"""The rules of the evaluation, written down before the first run. Changing them after seeing results would be cheating.

If a rule here ever has to change, say so in docs/research/evaluation.md and run everything again.
"""

from __future__ import annotations

from dataclasses import dataclass

CALIBRATION_SEEDS = tuple(range(1001, 1011))  # used only to choose alert lines
TEST_SEEDS = tuple(range(1, 31))  # used only to measure
MAX_FALSE_ALARMS = 0.05  # every approach gets the lowest alert line that keeps false alarms at or below this share
REVIEW_DAYS = 7  # how often each approach looks at the company
GRADUAL_MIN_STEPS, GRADUAL_MIN_DAYS = 3, 42  # what counts as slow accumulation
SIMILAR_REDUCTION = 0.20  # H4: a loss of up to this much exposure reduction still counts as "similar"
RESAMPLES = 2000  # for the 95% intervals
SIZES = (1, 2, 4, 8, 16)  # copies of the company, for the timing test

APPROACHES = {
    "static": "Fixed rules: compares registry, approvals and logs line by line. No graph, no history.",
    "graph": "Trust graph: follows delegations, tokens and shared trace ids, as things stand on the day of the review.",
    "temporal": "Trust graph with time: also uses timing between events and lets changes add up.",
}
DATASETS = {
    "company": "The fictional company as TrustTrace shows it. The detectors were developed on it, so this is the easy case.",
    "random": "The same company plus problems and harmless look-alikes placed at random.",
    "damaged": "The random company, with 15% of log events, 30% of trace ids and 5% of approval records missing.",
}
JUDGED_ON = ("random", "damaged")  # never on the easy case
LOST_EVENTS, LOST_TRACES, LOST_APPROVALS = 0.15, 0.30, 0.05


@dataclass(frozen=True)
class Hypothesis:
    id: str
    claim: str
    rule: str


HYPOTHESES = (
    Hypothesis("H1", "Combining trace and timing evidence finds more hidden relationships than comparing the registry with "
               "logs.",
               "Recall of 'temporal' minus recall of 'static' is above zero."),
    Hypothesis("H2", "Following delegation lineage finds inflated authority that checking direct grants alone misses.",
               "Recall of 'graph' minus recall of 'static' is above zero."),
    Hypothesis("H3", "Scoring change cumulatively detects gradual drift sooner than a per-change threshold.",
               "Days until the alert for slowly accumulating identities, 'temporal' minus 'static', are below zero."),
    Hypothesis("H4", "Choosing a fix by attack paths and by what it breaks disrupts less work than disabling the identity, "
               "for similar risk reduction.",
               f"Disrupted work is lower, and exposure reduction is at most {SIMILAR_REDUCTION:.0%} points lower."),
)
VERDICT_RULE = ("Supported: the 95% interval of the difference per company lies fully on the predicted side in both the random "
                "and the damaged data. Mixed: in one of them. Otherwise not supported.")
