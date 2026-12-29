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
    attack_rules_off: tuple[str, ...] = ()  # names from RULES in engine/attack.py that should not be used
    max_paths: int = 2000
    # Containment
    approval_credit: float = 0.7  # value of putting a path behind human approval vs removing it
    recurring_days: int = 4  # distinct days of use before undocumented activity counts as real work
    undocumented_work_cost: float = 0.5  # cost of breaking undocumented work, relative to documented work
    minimum_reduction: float = 0.5  # a fix must remove at least this share of exposure to be "effective"
    max_changes: int = 3
    # Drift: most each kind of change can contribute (0 to 1). Below 1, so no single kind can max out the score
    drift_weight: dict[str, float] = field(default_factory=lambda: {
        "permission": 0.6, "delegation": 0.6, "behaviour": 0.5, "lifecycle": 0.5, "ownership": 0.4, "dependency": 0.3})
    # Drift: the amount of change at which each kind reaches half of its maximum
    drift_half: dict[str, float] = field(default_factory=lambda: {
        "permission": 20, "delegation": 20, "behaviour": 20, "lifecycle": 1, "ownership": 1, "dependency": 1})
    drift_alert: float = 30  # score from which an identity deserves attention, 0 to 100
    drift_sudden_step: float = 20  # weekly rise that counts as sudden rather than gradual
    behaviour_window_days: int = 30  # how long an unapproved action keeps counting
    owner_change_grace_days: int = 14  # time allowed to approve an ownership change
    # Trust debt: points for problems whose size is not already set by a permission's weight
    debt_points: dict[str, float] = field(default_factory=lambda: {
        "unregistered": 10, "no-owner": 6, "ungoverned-owner-change": 4, "orphaned-account": 8,
        "expired-credential": 6, "undeclared-link": 4, "dormant-credential": 2})
    debt_monthly_interest: float = 0.05  # unresolved problems grow by this much each month
    debt_max_months: float = 24  # after this, interest stops growing
    debt_combination: float = 0.25  # extra cost per additional kind of problem on the same identity
    dormant_days: int = 60  # a credential unused for this long is dormant
    # Detections: how much a problem of each kind matters. Our own judgement, like every weight in this file
    detection_severity: dict[str, str] = field(default_factory=lambda: {
        "unregistered-identity": "high", "unregistered-application": "medium", "no-owner": "medium", "unclear-owner": "medium",
        "ungoverned-owner-change": "medium", "orphaned-account": "high", "dormant-credential": "low",
        "expired-credential": "high", "credential-misuse": "high", "runtime-mismatch": "high",
        "unexpected-connection": "high", "undeclared-delegation": "high", "circular-trust": "medium",
        "deep-delegation": "low", "authority-expansion": "high", "excessive-delegation": "high",
        "unapproved-permission": "high", "permission-accumulation": "medium", "self-approval": "high"})
    max_delegation_depth: int = 3  # delegations a permission may pass through before that is worth a question
    accumulation_min_steps: int = 3  # different days on which unapproved permissions were added
    accumulation_min_days: int = 21  # between the first and the last of them
    low_severity: float = 12  # a problem at or below this many points looks minor by itself
