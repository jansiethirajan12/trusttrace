"""Small experiments of your own: what may be chosen, and how the outcome is written down.

This file never touches the known answers, so the API may use it. experiment_run.py does the measuring, in a process of its own.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields

from .protocol import CALIBRATION_SEEDS, LOST_APPROVALS, LOST_EVENTS, LOST_TRACES, TEST_SEEDS
from .report import DAYS, FIXES, POINTS, SHARES, show, table

MOST_COMPANIES, LAST_SEED = 5, CALIBRATION_SEEDS[0] - 1  # companies that chose the alert lines must never be measured
PROBLEMS = {"random": "The company plus problems and harmless look-alikes placed at random",
            "company": "The company as TrustTrace shows it, the easy case"}
APPROACHES = ("static", "graph", "temporal")
REACTIONS = ("disable", "revoke-unapproved", "recommended")
COMPARED = ("links_recall", "inflation_recall", "inflation_precision", "targets_found", "alerts_recall", "false_alarm_rate",
            "gradual_delay_days")
CAUTION = ("A small experiment on made-up companies. It can show a direction, but it does not replace the evaluation: that one "
           "measured 30 companies per data set by rules fixed beforehand.")


@dataclass(frozen=True)
class Settings:
    """Everything that decides the outcome. The same settings and the same code always give the same numbers."""

    problems: str = "random"
    first: int = 1  # number of the first made-up company
    companies: int = 3
    lost_events: int = 0  # percent of the log lines that are missing
    lost_traces: int = 0  # percent of the trace ids
    lost_approvals: int = 0  # percent of the approval records

    def __post_init__(self) -> None:
        if self.problems not in PROBLEMS:
            raise ValueError(f"problems must be one of: {', '.join(PROBLEMS)}")
        if not 1 <= self.companies <= MOST_COMPANIES:
            raise ValueError(f"choose 1 to {MOST_COMPANIES} companies")
        if not (1 <= self.first and self.first + self.companies - 1 <= LAST_SEED):
            raise ValueError(f"companies are numbered 1 to {LAST_SEED}")
        if any(not 0 <= x <= 90 for x in self.losses):
            raise ValueError("a loss goes from 0 to 90 percent")

    @property
    def losses(self) -> tuple[int, int, int]:
        return self.lost_events, self.lost_traces, self.lost_approvals

    @property
    def seeds(self) -> tuple[int, ...]:
        return tuple(range(self.first, self.first + self.companies))

    @property
    def published_as(self) -> str | None:
        """The data set of the evaluation that has these settings, if there is one."""
        if not any(self.losses):
            return self.problems
        fixed = tuple(round(100 * x) for x in (LOST_EVENTS, LOST_TRACES, LOST_APPROVALS))
        return "damaged" if self.problems == "random" and self.losses == fixed else None

    @property
    def lines_of(self) -> str:
        """Alert lines are not chosen again. With missing records, those of the damaged data set are used."""
        return "damaged" if any(self.losses) else self.problems

    @property
    def measurements(self) -> int:
        """With missing records, every company is measured a second time with complete ones, to compare."""
        return self.companies * (2 if any(self.losses) else 1)

    def was_published(self) -> bool:
        return set(self.seeds) <= set(TEST_SEEDS)

    def command(self) -> str:
        chosen = " ".join(f"--{f.name.replace('_', '-')} {getattr(self, f.name)}" for f in fields(self))
        return f"python -m trusttrace.research.experiment_run {chosen}"


def render(made: dict) -> str:
    """The report of one experiment, as Markdown. `made` is a stored experiment."""
    s, r = Settings(**made["settings"]), made["result"]
    lost = f"{s.lost_events}% of the log lines, {s.lost_traces}% of the trace ids and {s.lost_approvals}% of the approvals"
    companies = f"{s.seeds[0]} to {s.seeds[-1]}" if s.companies > 1 else f"{s.first}"
    out = [f"# TrustTrace experiment {made['id']}", "", f"> {CAUTION}", "",
           f"Run by {made['by']} on {made['at'][:16].replace('T', ' ')} UTC.", "", "## Setup", "",
           f"- Problems: {PROBLEMS[s.problems]}.", f"- Companies: number {companies}.",
           f"- Missing on purpose: {lost}.", f"- Alert lines: those chosen for the data set \"{s.lines_of}\", "
           + ", ".join(f"{n} {r['alert_lines'][n]:g}" for n in APPROACHES) + ".",
           f"- Code: `{made['fingerprint'][:16]}`", "", "## Results", "",
           "Mean over the companies, with a 95% interval in brackets. With so few companies the interval is only a rough "
           "guide, and with one there is none.", "",
           *table(r["summary"]["approaches"], list(APPROACHES), SHARES, True),
           *table(r["summary"]["approaches"], list(APPROACHES), DAYS, False, False), "",
           "Ways to react to an inflated identity:", "",
           *table(r["summary"]["containment"], list(REACTIONS), FIXES, True),
           *table(r["summary"]["containment"], list(REACTIONS), POINTS, False, False)]
    if r["change"]:
        names = SHARES | DAYS
        out += ["", "## What the missing records changed", "",
                "The same companies with missing records, minus the same companies with complete ones, with the same alert "
                "lines. For shares, percentage points.", "",
                "| | " + " | ".join(APPROACHES) + " |", "|---|" + "---|" * len(APPROACHES)]
        out += [f"| {names[m]} | " + " | ".join(show(r["change"][a][m], m in SHARES) for a in APPROACHES) + " |"
                for m in COMPARED]
    if r["matches_published"] is not None:
        said = ("Every value equals the published one for these companies." if r["matches_published"]
                else "**Some values differ from the published ones, although the settings are the same.**")
        out += ["", "## Check against the evaluation", "", said]
    return "\n".join([*out, "", "## Repeat it", "", "In the `backend` folder, with the same version of the code:", "",
                      "```", s.command(), "```", ""])


def as_dict(s: Settings) -> dict:
    return asdict(s)
