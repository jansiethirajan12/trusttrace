"""How a risk gets its rating. The method is data: an administrator writes it, and every rating names the version it used.

People judge (how likely, how bad, does the control work). The method only calculates from their judgements, and says how.
`EXAMPLE` belongs to a fictional bank. It is not a standard, and no bank's real method.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..model import CATEGORIES, KINDS, Refused

NATURES = next(f.options for f in KINDS["control"].fields if f.name == "nature")
# What can be said about a control. Only the first two lower a risk, and both need accepted evidence
CONCLUSIONS = {
    "effective": "works as intended",
    "partly": "works with gaps",
    "failed": "was shown not to work",
    "not-shown": "nobody has shown whether it works",
}
AXES = ("likelihood", "impact")
OWNER = "risk-owner"  # stands for the owner of the risk in lists of people who may accept

EXAMPLE = {
    "likelihood": [
        {"name": "rare", "meaning": "Less than once in ten years"},
        {"name": "unlikely", "meaning": "Once in three to ten years"},
        {"name": "possible", "meaning": "Once in one to three years"},
        {"name": "likely", "meaning": "About once a year"},
        {"name": "expected", "meaning": "Several times a year"},
    ],
    "impact": [
        {"name": "minor", "meaning": "Noticed inside one team only"},
        {"name": "limited", "meaning": "Some customers wait for hours"},
        {"name": "serious", "meaning": "Many customers affected, or a loss that has to be reported inside"},
        {"name": "major", "meaning": "An important service stops for a day, or the authority has to be told"},
        {"name": "severe", "meaning": "The bank can no longer do its main work"},
    ],
    "areas": ["customers", "money", "law", "operations"],
    "ratings": ["low", "moderate", "high", "critical"],
    # one row per likelihood, from rare to expected; one column per impact, from minor to severe
    "matrix": [
        ["low", "low", "low", "moderate", "moderate"],
        ["low", "low", "moderate", "moderate", "high"],
        ["low", "moderate", "moderate", "high", "high"],
        ["low", "moderate", "high", "high", "critical"],
        ["moderate", "moderate", "high", "critical", "critical"],
    ],
    "lowers": {"effective": 2, "partly": 1},  # by how many levels
    "axis": {"preventive": "likelihood", "detective": "impact", "corrective": "impact"},
    "combine": "strongest",  # or "sum": whether several controls on the same side add up
    "most": 3,  # no more than this many levels on one side, however many controls there are
    "appetite": {**dict.fromkeys(CATEGORIES, "moderate"), "data-protection": "low", "privileged-access": "low"},
    "review_days": {"low": 365, "moderate": 180, "high": 90, "critical": 30},
    "escalate_days": {"low": 90, "moderate": 60, "high": 14, "critical": 3},
    "escalate_to": "Technology Risk",
    "accept": {
        "low": {"by": [OWNER, "Technology Risk"], "days": 365},
        "moderate": {"by": ["Technology Risk"], "days": 180},
        "high": {"by": ["Technology Risk"], "days": 60},
        "critical": {"by": [], "days": 0},  # nobody may accept it
    },
    "second_line": ["Information Security", "Technology Risk"],
}


@dataclass(frozen=True)
class Method:
    version: int
    body: dict

    def __getitem__(self, name: str):
        return self.body[name]

    def rating(self, likelihood: int, impact: int) -> str:
        return self["matrix"][likelihood - 1][impact - 1]

    def worse(self, a: str, b: str) -> bool:
        return self.rank(a) > self.rank(b)

    def rank(self, rating: str) -> int:
        """A rating that this version no longer knows counts as the worst, so nothing looks harmless by accident."""
        return self["ratings"].index(rating) if rating in self["ratings"] else len(self["ratings"])

    def appetite(self, category: str) -> str:
        return self["appetite"][category]


@dataclass(frozen=True)
class Judged:
    """What the assessor concluded about one control."""

    control: str
    name: str
    nature: str
    conclusion: str
    reason: str = ""


@dataclass(frozen=True)
class Rating:
    inherent: str  # as if there were no controls
    residual: str  # with what the controls are shown to do
    likelihood: int  # after the controls
    impact: int
    why: tuple[str, ...]  # the whole calculation in sentences


def listed(words: list[str]) -> str:
    return f"{', '.join(words[:-1])} and {words[-1]}" if len(words) > 1 else "".join(words)


def rate(method: Method, likelihood: int, impacts: dict[str, int], controls: list[Judged]) -> Rating:
    """The calculation, and nothing else. The same input gives the same answer, and `why` can be followed by hand."""
    impact = max(impacts.values())
    worst = [area for area in method["areas"] if impacts[area] == impact]
    inherent = method.rating(likelihood, impact)
    of = {"likelihood": len(method["likelihood"]), "impact": len(method["impact"])}
    why = [
        f"Likelihood is judged as {likelihood} of {of['likelihood']}, {method['likelihood'][likelihood - 1]['name']}.",
        f"Impact counts as {impact} of {of['impact']}, {method['impact'][impact - 1]['name']}: "
        f"the highest judgement decides ({listed(worst)}).",
        f"Without controls, the matrix gives {inherent}.",
    ]
    steps: dict[str, list[int]] = {axis: [] for axis in AXES}
    for c in controls:
        axis, by = method["axis"][c.nature], method["lowers"].get(c.conclusion, 0)
        if by:
            steps[axis].append(by)
            why.append(f"{c.name} {CONCLUSIONS[c.conclusion]}. It is {c.nature}, so it lowers the {axis} by {by}.")
        else:
            why.append(f"{c.name} lowers nothing: {_because(c.conclusion)}.")
    if not controls:
        why.append("No control in operation is connected, so nothing lowers it.")
    down = {}
    for axis, found in steps.items():
        total = (sum(found) if method["combine"] == "sum" else max(found)) if found else 0
        down[axis] = min(total, method["most"])
        if len(found) > 1:
            how = "add up" if method["combine"] == "sum" else "do not add up: the strongest counts"
            why.append(f"Several controls lower the {axis}. Under this method they {how}, which gives {down[axis]}.")
        elif total > down[axis]:
            why.append(f"This method lowers the {axis} by {method['most']} at most.")
    after = {"likelihood": max(1, likelihood - down["likelihood"]), "impact": max(1, impact - down["impact"])}
    residual = method.rating(after["likelihood"], after["impact"])
    why.append(
        f"With controls, likelihood {after['likelihood']} and impact {after['impact']} give {residual}."
        if any(down.values())
        else f"So it stays {residual}."
    )
    return Rating(inherent, residual, after["likelihood"], after["impact"], tuple(why))


def _because(conclusion: str) -> str:
    return {"failed": "it was shown not to work"}.get(conclusion, "nobody has shown whether it works")


# --- checking a method before it is stored ---------------------------------


def _need(ok: bool, problem: str) -> None:
    if not ok:
        raise Refused(problem)


def _number(x: object, low: int, high: int) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and low <= x <= high


def _text(x: object, limit: int = 200) -> bool:
    return isinstance(x, str) and 0 < len(x.strip()) <= limit


def _names(items: object, low: int, high: int) -> bool:
    return (
        isinstance(items, list)
        and low <= len(items) <= high
        and all(_text(x, 60) for x in items)
        and (len(set(items)) == len(items))
    )


def checked(body: dict, departments: set[str]) -> dict:
    """Refuses a method that could not give an answer, or that would reward the wrong thing. Returns only what is known."""
    missing = sorted(set(EXAMPLE) - set(body))
    _need(not missing, f"the method does not say: {', '.join(missing)}")
    _need(set(body) == set(EXAMPLE), f"the method says something unknown: {', '.join(sorted(set(body) - set(EXAMPLE)))}")
    m = body
    for axis in AXES:
        scale = m[axis]
        _need(isinstance(scale, list) and 3 <= len(scale) <= 7, f"a scale for {axis} has 3 to 7 levels")
        _need(
            all(
                isinstance(x, dict) and set(x) == {"name", "meaning"} and _text(x["name"], 60) and _text(x["meaning"])
                for x in scale
            ),
            f"every level of {axis} needs a name and a meaning",
        )
        _need(len({x["name"] for x in scale}) == len(scale), f"two levels of {axis} have the same name")
    _need(_names(m["areas"], 1, 8), "name 1 to 8 different areas in which harm is judged")
    _need(_names(m["ratings"], 2, 6), "name 2 to 6 different ratings, from the best to the worst")
    ratings, rows = m["ratings"], m["matrix"]
    _need(
        isinstance(rows, list)
        and len(rows) == len(m["likelihood"])
        and all(isinstance(r, list) and len(r) == len(m["impact"]) and all(x in ratings for x in r) for r in rows),
        "the matrix needs one known rating for every pair of likelihood and impact",
    )
    rank = [[ratings.index(x) for x in row] for row in rows]
    _need(
        all(a <= b for row in rank for a, b in zip(row, row[1:], strict=False))
        and all(a <= b for x, y in zip(rank, rank[1:], strict=False) for a, b in zip(x, y, strict=True)),
        "in the matrix, a higher likelihood or impact may never give a better rating",
    )
    lowers = m["lowers"]
    _need(
        isinstance(lowers, dict)
        and set(lowers) == {"effective", "partly"}
        and all(_number(x, 0, 6) for x in lowers.values())
        and lowers["partly"] <= lowers["effective"],
        "say by how much an effective and a partly effective control lower a risk. Failed or untested ones never do",
    )
    _need(
        isinstance(m["axis"], dict) and set(m["axis"]) == set(NATURES) and all(x in AXES for x in m["axis"].values()),
        f"say for {', '.join(NATURES)} controls whether they lower likelihood or impact",
    )
    _need(m["combine"] in ("strongest", "sum"), "several controls either add up, or the strongest counts")
    _need(_number(m["most"], 1, 6), "limit the effect of controls to 1 to 6 levels")
    _need(
        isinstance(m["appetite"], dict)
        and set(m["appetite"]) == set(CATEGORIES)
        and all(x in ratings for x in m["appetite"].values()),
        "set the appetite for every category to one of the ratings",
    )
    for key, what in (("review_days", "be looked at again"), ("escalate_days", "be escalated")):
        _need(
            isinstance(m[key], dict) and set(m[key]) == set(ratings) and all(_number(x, 1, 1000) for x in m[key].values()),
            f"say for every rating after how many days (1 to 1000) a risk has to {what}",
        )
    _need(m["escalate_to"] in departments, "escalation has to go to a department that exists")
    _need(
        isinstance(m["second_line"], list) and m["second_line"] and all(x in departments for x in m["second_line"]),
        "name at least one department for independent checks that exists",
    )
    _need(isinstance(m["accept"], dict) and set(m["accept"]) == set(ratings), "say for every rating who may accept it")
    for rating, rule in m["accept"].items():
        _need(
            isinstance(rule, dict)
            and set(rule) == {"by", "days"}
            and isinstance(rule["by"], list)
            and all(x == OWNER or x in departments for x in rule["by"])
            and _number(rule["days"], 1 if rule["by"] else 0, 1000),
            f"say who may accept a risk rated {rating}, and for how many days at most (1 to 1000), or that nobody may",
        )
    return {k: m[k] for k in EXAMPLE}
