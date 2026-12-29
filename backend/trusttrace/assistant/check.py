"""Decides which sentences of an answer may be shown. This is ordinary code, so a model cannot talk its way past it.

A sentence must cite facts, and may only use names, numbers, dates and serious words that occur in the facts it cites.
This proves that nothing was invented out of thin air. It does NOT prove that the sentence understood its facts, which is
why the website always shows the cited facts next to it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from .facts import CERTAINTY, Dossier

KINDS = ("fact", "hypothesis", "next-step")
MAX_LENGTH, MAX_STATEMENTS = 500, 14

ID = re.compile(r"\b[a-z]{2,12}:[a-z0-9][\w.-]*(?:#\w+)?", re.I)
NUMBER = re.compile(r"(?<![\w.])(\d+(?:,\d{3})*(?:\.\d+)?)\s*(%|percent\b)?", re.I)
MONTHS = "January February March April May June July August September October November December".split()
SMALL = {w: i for i, w in enumerate("two three four five six seven eight nine ten eleven twelve".split(), 2)}
NOTED = re.compile(r"[\s(\[]*\bS\d+(?:\s*,\s*S\d+)*[)\]]*\.?$")  # models like to repeat their sources in the text
MAYBE = re.compile(r"\b(may|might|could|possible|possibly|perhaps)\b", re.I)
IMAGINED = re.compile(r"\b(if|could|would|might|may|simulat\w+|rehears\w+)\b", re.I)
# Words that would change what a reader does. They need a cited fact that uses the same word
SERIOUS = re.compile(r"\b(safe|harmless|secure|vulnerab|exploit|breach|compromis|malicious|attack|steal|stole|hack|legitimate|"
                     r"intentional|deliberate|confirm|prove|guarantee|risk|admin|deploy|approv|unapprov|regist|unregist)", re.I)
HAPPENED = re.compile(r"\b(?:was|were|is|are|been|got|being)\s+(?:\w+\s+)?(?:compromised|breached|hacked|exploited|attacked|"
                      r"stolen)\b", re.I)
NEGATION = re.compile(r"\b(?:not|no|never|without|nobody|lacks?|lacking|missing|\w+n't)\b", re.I)


@dataclass(frozen=True)
class Statement:
    text: str
    kind: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class Shown:
    text: str
    kind: str
    status: str  # how we know it. Decided here, never by the model. Empty for a next step, which claims nothing
    sources: tuple[str, ...]


@dataclass(frozen=True)
class Withheld:
    text: str
    reason: str


def _plain(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.lower())


def _with_words(text: str) -> str:
    """Dates such as 2026-09-17 become 17 September 2026, the way the facts write them."""
    def spell(m: re.Match) -> str:
        month = int(m[2])
        return f"{int(m[3])} {MONTHS[month - 1]} {m[1]}" if 1 <= month <= 12 else m[0]
    return re.sub(r"\b(\d{4})-(\d\d)-(\d\d)(?:T[\d:.]+Z?)?\b", spell, text)


def _numbers(text: str) -> set[tuple[float, bool]]:
    text = ID.sub(" ", _with_words(text))
    found = {(float(m[1].replace(",", "")), bool(m[2])) for m in NUMBER.finditer(text)}
    return found | {(float(SMALL[w]), False) for w in _plain(text).split() if w in SMALL}


def _months(text: str) -> set[str]:
    # "may" is usually the verb, so May only counts as a month next to a number
    text = ID.sub(" ", _with_words(text))
    return {m for m in MONTHS if re.search(r"\d May\b|\bMay \d" if m == "May" else rf"\b{m}\b", text)}


def _polarity(text: str, stem: str) -> set[bool]:
    """Is something said to be approved (True) or not (False)? Looks for a "not" shortly before the word."""
    out = set()
    for m in re.finditer(rf"\b(un)?{stem}\w*", text, re.I):
        before = re.split(r"[.;,:]", text[: m.start()])[-1].split()[-4:]
        out.add(not (m[1] or NEGATION.search(" ".join(before))))
    return out


class Checker:
    def __init__(self, dossier: Dossier, names: Iterable[str] = ()):
        """`names` are all names in the company. Single words such as "storefront" are too ordinary to check."""
        self.dossier = dossier
        self.facts = {f.id: f for f in dossier.facts}
        self.names = {p for n in names if " " in (p := _plain(n.split(":")[-1]).strip())}

    def problem(self, s: Statement, allowed: Iterable[str] = KINDS) -> str | None:
        """Why this sentence may not be shown, or None if it may."""
        if s.kind not in allowed:
            return "not the kind of statement that was asked for"
        if not s.text.strip() or len(s.text) > MAX_LENGTH:
            return "empty or too long"
        if re.search(r"https?:|www\.|[<>`]|\]\(", s.text.replace("->", "")):
            return "contains a link or formatting"
        if not s.sources:
            return "cites no fact"
        if unknown := [x for x in s.sources if x not in self.facts]:
            return f"cites {unknown[0]}, which does not exist"
        cited = " ".join(self.facts[x].text for x in s.sources)
        return (self._names(s.text, cited) or self._numbers(s.text, cited)
                or (self._claims(s, cited) if s.kind == "fact" else self._guess(s)))

    def _names(self, text: str, cited: str) -> str | None:
        known = f"{cited} {self.dossier.about}"
        ids = {i.lower().rstrip(".-") for i in ID.findall(known)}
        ids |= {i.split("#")[0] for i in ids}
        for i in ID.findall(text):
            if i.lower().rstrip(".-") not in ids:
                return f"names {i}, which its facts do not mention"
        said, there = f" {_plain(text)} ", f" {_plain(known)} "
        return next((f"names {n}, which its facts do not mention" for n in sorted(self.names)
                     if f" {n} " in said and f" {n} " not in there), None)

    def _numbers(self, text: str, cited: str) -> str | None:
        there = _numbers(cited)
        there |= {(float(round(v)), p) for v, p in there}  # 68.2 may be called 68
        for value, percent in sorted(_numbers(text)):
            if (value, percent) not in there:
                return f"says {value:g}{'%' if percent else ''}, which its facts do not"
        if other := _months(text) - _months(cited):
            return f"says {min(other)}, which its facts do not"
        return None

    def _claims(self, s: Statement, cited: str) -> str | None:
        for word in SERIOUS.findall(s.text):
            stem = word.lower().removeprefix("un")
            if stem not in cited.lower():
                return f'uses a word like "{word.lower()}", which its facts do not'
        for stem in ("approv", "regist"):
            if not _polarity(s.text, stem) <= _polarity(cited, stem):
                return "turns what its facts say about approval or registration around"
        if HAPPENED.search(s.text) and not IMAGINED.search(s.text):
            return "presents a possible attack as something that happened"
        if any(self.facts[x].status == "simulated" for x in s.sources) and not IMAGINED.search(s.text):
            return "presents a simulation as a fact"
        return None

    def _guess(self, s: Statement) -> str | None:
        return "is a guess that is not worded as one" if s.kind == "hypothesis" and not MAYBE.search(s.text) else None

    def split(self, statements: Iterable[Statement], allowed: Iterable[str]) -> tuple[list[Shown], list[Withheld]]:
        shown: list[Shown] = []
        withheld: list[Withheld] = []
        for s in statements:
            text = NOTED.sub("", " ".join(s.text.split()))
            if any(text == x.text for x in shown):
                continue
            reason = self.problem(s, allowed) or ("too many statements" if len(shown) >= MAX_STATEMENTS else None)
            if reason:
                withheld.append(Withheld(text[:MAX_LENGTH], reason))
                continue
            shown.append(Shown(text, s.kind, self._status(s), tuple(dict.fromkeys(s.sources))))
        return shown, withheld

    def _status(self, s: Statement) -> str:
        """A statement is only as certain as the weakest fact behind it, and a hypothesis is always a guess."""
        weakest = max((self.facts[x].status for x in s.sources), key=CERTAINTY.index)
        return {"next-step": "", "hypothesis": "inferred"}.get(s.kind, weakest)
