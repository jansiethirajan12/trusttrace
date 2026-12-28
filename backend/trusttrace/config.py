"""Every tunable number in one place, so a score can always be explained and challenged.

These weights are judgement calls made for this prototype, not industry-standard values.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Config:
    # How powerful each action is
    action_weight: dict[str, float] = field(
        default_factory=lambda: {"read": 1, "write": 3, "deploy": 6, "admin": 8}
    )
    # How sensitive each class of data is
    data_weight: dict[str, float] = field(
        default_factory=lambda: {"internal": 1, "confidential": 3, "restricted": 5}
    )
    # Discovery: evidence needed before a link may be inferred
    trace_min_count: int = 3
    timing_window_seconds: float = 10
    timing_min_count: int = 5
    timing_max_chance: float = 1e-6  # largest acceptable probability of pure coincidence
    # Rehearsal
    critical_service_level: int = 4
    max_path_steps: int = 14
    max_paths: int = 2000
    # Containment
    approval_credit: float = 0.7  # value of putting a path behind human approval vs removing it
    recurring_days: int = 4  # distinct days of use before undocumented activity counts as real work
    undocumented_work_cost: float = 0.5  # cost of breaking undocumented work, relative to documented work
    minimum_reduction: float = 0.5  # a fix must remove at least this share of exposure to be "effective"
    max_changes: int = 3
