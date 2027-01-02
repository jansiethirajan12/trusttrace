"""What a planned change of an application would touch, by which way, and what has to be looked at again. Pure functions.

It follows recorded connections. It says what could be affected, not that something will happen, and it cannot know what nobody
has recorded.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..access.model import Book
from ..access.rules import effective
from ..controls.rules import latest
from ..model import KINDS, Link, Record, Refused, Register
from ..risk.model import RiskBook
from ..trace import Step, trace
from .model import AREAS, CHANGES, FACTS, GovRequest

GROUPS = {
    "services": "Business services",
    "applications": "Other applications",
    "identities": "People, accounts and agents",
    "permissions": "Permissions",
    "apis": "APIs",
    "third-parties": "Third parties",
    "controls": "Controls",
    "risks": "Risks",
    "exceptions": "Exceptions",
    "projects": "Projects",
}
EVERYTHING = tuple(GROUPS)
WORKS = ("services", "applications")  # whoever relies on it
TOUCHES = {
    "criticality": (*WORKS, "third-parties", "controls", "risks", "exceptions"),
    "data_class": ("identities", "permissions", "apis", "third-parties", "controls", "risks", "exceptions"),
    "hosting": (*WORKS, "identities", "apis", "third-parties", "controls", "risks", "exceptions"),
    "technology": (*WORKS, "apis", "controls", "risks"),
    "add-provider": ("third-parties", "apis", "controls", "risks", "exceptions"),
    "end-provider": (*WORKS, "third-parties", "identities", "apis", "controls", "risks", "exceptions"),
    "add-need": ("applications", "controls", "risks"),
    "end-need": ("applications", "controls", "risks"),
    "switch-off": EVERYTHING,
}
LINKED = {  # change: relation, kind of the other record, whether the connection must be there already
    "add-provider": ("provides", "third-party", False),
    "end-provider": ("provides", "third-party", True),
    "add-need": ("needs", "application", False),
    "end-need": ("needs", "application", True),
}
FACT = {"add-provider": "providers", "end-provider": "providers", "add-need": "needs", "end-need": "needs"}


@dataclass(frozen=True)
class Change:
    app: str
    what: str
    value: str | None = None


@dataclass(frozen=True)
class Affected:
    group: str
    id: str
    name: str
    why: str
    steps: tuple[Step, ...]  # the chain from the application to it
    certain: bool


@dataclass(frozen=True)
class Again:
    """Something whose answer rested on how the application was."""

    kind: str  # application, risk or control
    id: str
    name: str
    what: str
    why: str


@dataclass(frozen=True)
class Impact:
    change: Change
    before: str | None
    affected: tuple[Affected, ...]
    again: tuple[Again, ...]


def _spoken(text: str | None) -> str:
    return (text or "nothing on record").replace("-", " ")


def before(r: Register, c: Change) -> str | None:
    x = r.records[c.app]
    if c.what in LINKED:
        relation, _, _ = LINKED[c.what]
        there = {y.id for y in r.linked(c.app, relation, back=relation == "provides")}
        return c.value if c.value in there else None
    return x.status if c.what == "switch-off" else x[c.what]


def checked_change(r: Register, c: Change) -> Change:
    """Refuses what makes no sense, before anybody spends time on it."""
    x = r.records[c.app]
    if c.what not in CHANGES:
        raise Refused(f"a change is one of: {', '.join(CHANGES)}")
    if x.status == "retired":
        raise Refused("this application is switched off")
    if c.what == "switch-off":
        return replace(c, value=None)
    value = (c.value or "").strip()
    if c.what in LINKED:
        relation, kind, must = LINKED[c.what]
        other = r.records.get(value)
        if other is None or other.kind != kind or value == c.app:
            raise Refused(f"choose {'another application' if kind == 'application' else 'a third party'}")
        if other.status in ("retired", "ended") and not must:
            raise Refused(f"{other.name} is {other.status}")
        if (before(r, c) is not None) != must:
            raise Refused(f"{other.name} is {'not connected' if must else 'already connected'}")
        return replace(c, value=value)
    field = next(f for f in KINDS["application"].fields if f.name == c.what)
    if not value or (field.options and value not in field.options) or len(value) > 200:
        allowed = ", ".join(field.options) or "a text of at most 200 characters"
        raise Refused(f"'{field.label}' must be: {allowed}")
    if value == x[c.what]:
        raise Refused("nothing would change")
    return replace(c, value=value)


def sentence(r: Register, c: Change) -> str:
    """'Where it runs: private cloud, then public cloud'"""
    if c.what == "switch-off":
        return CHANGES[c.what]
    if c.what in LINKED:
        return f"{CHANGES[c.what]}: {r.records[c.value].name}"
    return f"{CHANGES[c.what]}: {_spoken(before(r, c))}, then {_spoken(c.value)}"


def sentence_of(r: Register, q: GovRequest) -> str:
    """What a finished change did, in words that stay true afterwards."""
    if q.value is None:
        return CHANGES[q.topic]
    value = r.records[q.value].name if q.topic in LINKED else q.value.replace("-", " ")
    return f"{CHANGES[q.topic]}: {value}"


def _planned(r: Register, c: Change) -> Register:
    """The records with a planned connection added. An ended one stays, because whoever used it is affected by its end."""
    if c.what not in ("add-provider", "add-need"):
        return r
    relation = LINKED[c.what][0]
    ends = (c.value, c.app) if relation == "provides" else (c.app, c.value)
    return replace(r, links=(*r.links, Link(0, relation, *ends, "declared", r.today, note="planned")))


def impact(r: Register, book: Book, risks: RiskBook, c: Change) -> Impact:
    """Follows the connections of the application. What counts as affected depends on the kind of change."""
    planned, app = _planned(r, c), r.records[c.app]
    groups, found = TOUCHES[c.what], {}

    def add(group: str, x: Record, why: str, steps: tuple[Step, ...]) -> None:
        if group in groups and x.id not in found and x.status not in ("retired", "ended", "left", "closed"):
            found[x.id] = Affected(group, x.id, x.name, why, steps, all(s.link.basis != "inferred" for s in steps))

    def beside(relation: str, back: bool) -> list[tuple[Record, tuple[Step, ...]]]:
        """Directly connected records, and the connection."""
        return [
            (planned.records[k.source if back else k.target], (Step(k, back),))
            for k in planned.links
            if k.relation == relation and (k.target if back else k.source) == c.app
        ]

    other = c.value if c.what in LINKED else None
    for x, steps in beside("provides", True):
        if other is None or x.id == other:
            add("third-parties", x, "It provides or connects to the application", steps)
    for x, steps in beside("needs", False):
        if x.id == other:
            add("applications", x, "It would be needed" if c.what == "add-need" else "It is no longer needed", steps)
        elif c.what == "switch-off":
            add("applications", x, "It is no longer needed by this application", steps)
    for reached in trace(planned, c.app):
        x = planned.records[reached.id]
        if x.kind in ("service", "application"):
            between = len(reached.steps) - 1
            far = f"through {between} other{'s' if between > 1 else ''}" if between else "directly"
            add(f"{x.kind}s", x, f"Relies on it {far}", reached.steps)
    for x, steps in beside("uses", True):
        api = x["type"] == "api"
        belongs = {v.id for v in r.linked(x.id, "works-for")}
        if c.what != "end-provider" or api or other in belongs:
            add("apis" if api else "identities", x, "Can use it", steps)
    for x, steps in beside("runs-as", False):
        add("identities", x, "The application runs as this account", steps)
    for x, steps in beside("changes", True):
        add("projects", x, "Changes this application", steps)
    for x, steps in beside("covers", True):
        add("controls", x, "Is performed on it", steps)
    for x, steps in beside("affects", True):
        add("risks", x, "Would affect it", steps)
    for x, steps in beside("applies-to", True):
        add("exceptions", x, "Was permitted for it", steps)
    if other and r.records[other].kind == "third-party":
        for k in r.links:
            if k.relation == "affects" and k.target == other:
                way = next(s for v, s in beside("provides", True) if v.id == other)
                add("risks", r.records[k.source], "Speaks of this supplier", (*way, Step(k, True)))
    for x, steps in [(r.records[a.id], a.steps) for a in list(found.values()) if a.group == "risks"]:
        for k in r.links:
            if k.relation == "mitigates" and k.target == x.id:
                add("controls", r.records[k.source], f"Is meant to reduce '{x.name}'", (*steps, Step(k, True)))
    out = list(found.values())
    if "permissions" in groups:
        out += _permissions(r, book, app)
    order = list(GROUPS)
    out.sort(key=lambda a: (order.index(a.group), len(a.steps), a.name))
    return Impact(c, before(r, c), tuple(out), tuple(_again(r, risks, c, out)))


def _permissions(r: Register, book: Book, app: Record) -> list[Affected]:
    holders: dict[str, list[str]] = {}
    for who, perms in effective(r, book).items():
        for p in perms:
            holders.setdefault(p, []).append(r.records[who].name)
    return [
        Affected("permissions", p.id, p.label, _held(sorted(holders.get(p.id, []))), (), True)
        for p in book.permissions.values()
        if p.app == app.id
    ]


def _held(names: list[str]) -> str:
    return f"Held today by {', '.join(names)}" if names else "Held by nobody today"


def _again(r: Register, risks: RiskBook, c: Change, affected: list[Affected]) -> list[Again]:
    app, out = r.records[c.app], []
    if c.what != "switch-off":
        for area in FACTS[FACT.get(c.what, c.what)]:
            out.append(Again("application", app.id, app.name, AREAS[area], "The last answer rested on how it was before."))
    for a in affected:
        if a.group == "risks" and (now := risks.current(a.id)):
            out.append(Again("risk", a.id, a.name, f"It is rated {now.residual}", "It was rated before the change."))
        if a.group == "controls" and len(a.steps) == 1 and latest(r, a.id, "operation"):
            out.append(Again("control", a.id, a.name, "Whether it still works", "Its last test was before the change."))
    return out
