"""Turns engine results into short numbered facts. They are all an assistant ever sees, so it has nothing else to quote.

Every fact says how we know it and carries the ids of the records behind it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime

from ..domain import World
from ..engine.debt import TrustDebt
from ..engine.detections import detect
from ..engine.discovery import Discovery
from ..engine.graph import Edge, GraphChanges
from ..engine.history import DriftHistory
from ..engine.remediation import ContainmentLab, Outcome

# From most to least certain. A statement is only as certain as the weakest fact it rests on
CERTAINTY = ("declared", "observed", "calculated", "inferred", "simulated")
MOST_LISTED = 12
LINK = {"delegates_to": "delegates to", "runs_as": "runs as", "depends_on": "depends on", "has_access": "has access to",
        "possible_link": "may be linked to", "owns": "is accountable for", "holds_secret_of": "stores a secret of"}


@dataclass(frozen=True)
class Fact:
    id: str
    status: str
    text: str
    evidence: tuple[str, ...] = ()
    rule: str = ""  # the kind of problem, when the fact describes one
    key: bool = False  # belongs in a short summary


@dataclass(frozen=True)
class Dossier:
    about: str
    facts: tuple[Fact, ...]


class _Notes:
    def __init__(self) -> None:
        self.facts: list[Fact] = []

    def add(self, status: str, text: str, evidence: Iterable[str] = (), rule: str = "", key: bool = False) -> None:
        self.facts.append(Fact(f"S{len(self.facts) + 1}", status, text, tuple(evidence), rule, key))

    def add_some(self, items: list, add_one, what: str) -> None:
        """Long lists are cut, and the cut is stated, so nobody takes a part for the whole."""
        for item in items[:MOST_LISTED]:
            add_one(item)
        if len(items) > MOST_LISTED:
            self.add("calculated", f"{len(items) - MOST_LISTED} more {what} are not listed here.")


def date(when: datetime | str) -> str:
    when = datetime.fromisoformat(when) if isinstance(when, str) else when
    return f"{when.day} {when:%B %Y}"


def _percent(share: float) -> str:
    return f"{round(share * 100)}%"


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _list(names: Iterable[str]) -> str:
    return ", ".join(names)


def _period(signal: dict) -> str:
    if not signal.get("resolved"):
        return f"Since {date(signal['date'])}"
    return f"From {date(signal['date'])} until {date(signal['resolved'])}, solved since"


def about_identity(world: World, finding: dict, story: DriftHistory | None, alert_line: float) -> Dossier:
    """`finding` is what engine.findings.investigate returned, so the assistant and the ledger use the same result."""
    who, n, node = finding["identity"], _Notes(), world.nodes[finding["identity"]]
    seen, guessed = finding["observed"], finding["inferred"]
    calculated, simulated = finding["calculated"], finding["simulated"]
    kind = node.type.replace("_", " ")

    if node.registered:
        owner = f"Its registered owner is {node.owner}." if node.owner else "It has no registered owner."
        purpose = f' Its registered purpose reads "{node.purpose}".' if node.purpose else ""
        n.add("declared", f"{who} is a registered {kind}, created on {date(node.created_at)}. {owner}{purpose}", key=True)
    else:
        n.add("observed", f"The registry has no entry for {who}, so no owner and no purpose are on record for it.", key=True)
    for i in seen["issues"]:
        n.add("observed", f"{who}: {i['detail']}.", i["evidence"], i["rule"], key=True)
    for x in seen["lineage"]:
        used = f"used it {x['times_used']} times" if x["times_used"] else "never used it"
        n.add("observed", f"{who} holds {x['permission']} without approval and {used}. It was handed down along "
              f"{' -> '.join(x['chain'])}, and no approval exists from {x['approval_lost_at']} onwards.",
              x["evidence"], key=True)
    for status, group in (("observed", seen), ("inferred", guessed)):
        for r in group["relationships"]:
            sure = "" if status == "observed" else f" This is a guess with {_percent(r['confidence'])} confidence."
            n.add(status, f"First seen on {date(r['first_seen'])}: {r['explanation']}.{sure}", r["evidence"],
                  "undeclared-link" if status == "inferred" else "undocumented-link", key=status == "inferred")

    if calculated["contributions"]:
        n.add("calculated", f"{_percent(calculated['authority_inflation'])} of the authority of {who}, by weight, has no "
              "valid approval.", key=True)
    drift = calculated["drift"]
    if drift["score"]:
        alert = f" It first crossed the line on {date(story.first_alert)}." if story and story.first_alert else ""
        side = "at or above" if drift["score"] >= alert_line else "below"
        n.add("calculated", f"The trust drift of {who} is {drift['score']:g} out of 100, {side} the alert line of "
              f"{alert_line:g}.{alert}", key=True)
    told = {i["rule"].removesuffix("-identity") for i in seen["issues"]} | {"undeclared-link"}
    n.add_some([s for s in drift["timeline"] if s["rule"] not in told], lambda s: n.add(
        "observed", f"{_period(s)}: {who}: {s['detail']}.", s["evidence"], s["rule"]), "drift events")
    if calculated["trust_debt"]:
        n.add("calculated", f"{who} carries {calculated['trust_debt']:g} trust debt points. Points are not money.")

    if simulated["targets"]:
        at_least = "at least " if simulated["path_count_is_minimum"] else ""
        n.add("simulated", f"If {who} were compromised, the attacker could reach {_list(sorted(simulated['targets']))} over "
              f"{at_least}{simulated['path_count']} routes. This was calculated on a copy; no exploit was tested.", key=True)
    if best := simulated["recommendation"]:
        cost = ("It would stop no known work." if best["breaks_nothing_known"] else
                f"It would stop {len(best['work_broken'])} and slow down {len(best['work_slowed'])} known jobs.")
        n.add("simulated", f"The best fix found in the simulation is: {best['action']}. It would lower the exposure of {who} "
              f"by {_percent(best['reduction'])}. {cost}", rule="recommendation", key=True)
        if best["still_exposed"]:
            n.add("simulated", f"After that fix, an attacker could still reach {_list(best['still_exposed'])}.")
    if not finding["rules"]:
        n.add("calculated", f"No rule matched {who}. That means nothing was found, not that nothing is wrong.", key=True)
    return Dossier(who, tuple(n.facts))


def about_fixes(who: str, lab: ContainmentLab) -> Dossier:
    """The choice between fixes: what each would close, and what it would cost. The best one of every kind."""
    n, best = _Notes(), lab.recommend()
    before = lab.before
    if not before.targets:
        n.add("simulated", f"If {who} were compromised, the attacker could reach nothing sensitive, so there is nothing to "
              "weigh up.", key=True)
        return Dossier(who, tuple(n.facts))
    n.add("simulated", f"If {who} were compromised, the attacker could reach {_list(sorted(before.targets))}. Its exposure "
          f"would be {before.exposure:g}.", key=True)
    kinds: dict[str, Outcome] = {}
    for o in lab.rank():
        if o.reduction > 0:
            kinds.setdefault(o.fixes[0].kind, o)

    def effect(o: Outcome) -> str:
        if o.safe:
            cost = "It would stop no known work."
        else:
            named = [w.name for w in (*o.broken, *o.slowed)]
            cost = (f"It would stop {len(o.broken)} and slow down {len(o.slowed)} known jobs, for example {named[0]}."
                    + (f" Services that would suffer: {_list(o.services)}." if o.services else ""))
        return f"It would lower the exposure of {who} by {_percent(o.reduction)}. {cost}"

    if best:
        n.add("simulated", f"The best fix found in the simulation is: {best.label}. {effect(best)}", rule="recommendation",
              key=True)
        if not best.safe:
            n.add("simulated", "No fix was found that would leave all known work untouched, so a person must weigh the cost.",
                  key=True)
    else:
        n.add("simulated", "The simulation found no fix that would remove enough of the exposure.", key=True)
    n.add_some([o for o in kinds.values() if best is None or o.fixes != best.fixes], lambda o: n.add(
        "simulated", f"Another option in the simulation is: {o.label}. {effect(o)}", key=True), "options")
    return Dossier(who, tuple(n.facts))


def about_company(found: Discovery, stories: Mapping[str, DriftHistory], debt: TrustDebt, alert_line: float) -> Dossier:
    world, n = found.world, _Notes()
    identities = [x for x in world.nodes.values() if x.is_identity]
    n.add("calculated", f"The records cover {len(identities)} identities on {date(world.now)}. "
          f"{sum(not x.registered for x in identities)} of them are not in the registry.", key=True)
    alerts = sorted((s for s in stories.values() if s.now.score >= alert_line), key=lambda s: (-s.now.score, s.identity))
    n.add("calculated", f"{len(alerts)} identities are at or above the drift alert line of {alert_line:g} out of 100.",
          key=True)
    # The most serious come first, so whatever is cut is the least important
    n.add_some(detect(found), lambda i: n.add(
        "observed", f"{i.subject}: {i.detail}.", i.evidence, i.rule, key=i.severity == "high"), "problems")
    n.add_some(alerts, lambda s: n.add(
        "calculated", f"The trust drift of {s.identity} is {s.now.score:g} out of 100."
        + (f" It first crossed the alert line on {date(s.first_alert)}." if s.first_alert else "")), "identities over the line")
    n.add("calculated", f"The company carries {debt.total(world.now):g} trust debt points. Points are not money.", key=True)
    for rank, p in enumerate(debt.payoffs(world.now)[:5]):
        n.add("calculated", f"Resolving this problem would save {p.saves:g} trust debt points: {p.item.identity}: "
              f"{p.item.detail}.", p.item.evidence, p.item.kind, key=rank < 3)
    n.add_some([r for r in found.hidden if r.status == "inferred"], lambda r: n.add(
        "inferred", f"{r.source} may be linked to {r.target}, a guess with {_percent(r.confidence)} confidence: "
        f"{r.explanation}.", r.evidence, "undeclared-link"), "possible links")
    return Dossier("the company", tuple(n.facts))


def about_changes(world: World, changes: GraphChanges, stories: Mapping[str, DriftHistory],
                  since: datetime, until: datetime) -> Dossier:
    """What is different between two dates, using what is known today about both."""
    n = _Notes()
    n.add("calculated", f"Between {date(since)} and {date(until)}, "
          f"{_count(len(changes.new_nodes), 'identity or system', 'identities or systems')} and "
          f"{_count(len(changes.new_edges), 'trust link', 'trust links')} appeared, "
          f"{_count(len(changes.gone_edges), 'link', 'links')} ended and "
          f"{_count(len(changes.changed_edges), 'link', 'links')} changed.", key=True)

    def link(e: Edge) -> str:
        detail = f" ({e.detail})" if e.detail else ""
        return f"{e.source} {LINK[e.kind]} {e.target}{detail}"

    def new(id: str) -> None:
        in_registry = "is in the registry" if world.nodes[id].registered else "is not in the registry"
        n.add("observed", f"{id} appeared in this period and {in_registry}.", key=True)

    n.add_some(list(changes.new_nodes), new, "new identities or systems")
    crossed = [s for s in stories.values() if s.first_alert and since < s.first_alert <= until]
    n.add_some(sorted(crossed, key=lambda s: (s.first_alert, s.identity)), lambda s: n.add(
        "calculated", f"{s.identity} first crossed the drift alert line on {date(s.first_alert)}.", key=True), "alerts")
    for title, edges in (("New link", changes.new_edges), ("Ended link", changes.gone_edges),
                         ("Changed link", changes.changed_edges)):
        n.add_some(list(edges), lambda e, title=title: n.add(
            e.status, f"{title}: {link(e)}, since {date(e.since)}."
            + (f" This is a guess with {_percent(e.confidence)} confidence." if e.status == "inferred" else ""),
            e.evidence, key=True), f"links under '{title.lower()}'")
    return Dossier(f"{date(since)} to {date(until)}", tuple(n.facts))
