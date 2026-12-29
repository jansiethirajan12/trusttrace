"""Decides which sentences of an answer may be shown. This is ordinary code, so a model cannot talk its way past it.

A statement must cite facts, and may only use names, numbers, dates and serious words that occur in the facts it cites.
Its meaning is checked sentence by sentence, and part by part, so a harmless half cannot cover for an invented one.
This proves that nothing was invented out of thin air. It does NOT prove that the sentence understood its facts, which is
why the website always shows the cited facts next to it.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from .facts import CERTAINTY, Dossier

KINDS = ("fact", "hypothesis", "next-step")
MAX_LENGTH, MAX_STATEMENTS = 500, 14

ID = re.compile(r"\b[a-z]{2,12}:[a-z0-9][\w.-]*(?:#\w+)?", re.I)
NUMBER = re.compile(r"(?<![\w.])(\d+(?:,\d{3})*(?:\.\d+)?)\s*(%|percent\b)?", re.I)
MONTHS = "January February March April May June July August September October November December".split()
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
SMALL = {w: i for i, w in enumerate("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                    "sixteen seventeen eighteen nineteen".split(), 2)}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
LARGE = re.compile(r"\b(half|dozen|hundred|thousand|million|billion)s?\b", re.I)  # allowed only if a cited fact says it, too
RECENT = re.compile(r"\b(yesterday|last (?:night|week|month|year))\b", re.I)
NOTED = re.compile(r"[\s(\[]*\bS\d+(?:\s*,\s*S\d+)*[)\]]*\.?$")  # models like to repeat their sources in the text
MAYBE = re.compile(r"\b(may|might|could|possible|possibly|perhaps)\b", re.I)
IMAGINED = re.compile(r"\b(if|whether|could|would|might|may|possible|possibly|perhaps|simulat\w+|rehears\w+)\b", re.I)
# Words that would change what a reader does. They need a cited fact that uses the same word
SERIOUS = re.compile(r"\b(safe|harmless|secure|vulnerab|exploit|breach|compromis|malicious|attack|steal|stole|hack|legitimate|"
                     r"intentional|deliberate|confirm|prove|guarantee|risk|admin|deploy|approv|unapprov|regist|unregist)", re.I)
HAPPENED = re.compile(r"\b(?:was|were|is|are|been|got|being)\s+(?:\w+\s+)?(?:compromised|breached|hacked|exploited|attacked|"
                      r"stolen)\b|\b(?:attackers?|hackers?|intruders?|criminals?)\s+(?:\w+ly\s+)?(?:has|have|had|is|are|was|were|"
                      r"stole|broke|got|took|\w+ed)\b", re.I)
# A next step may ask about serious things ("find out whether it was approved") but may not claim them
CLAIMED = re.compile(r"\b(?:safe|safely|harmless|secure|malicious|vulnerabilit\w+|vulnerable|exploit\w*|breach\w*|"
                     r"compromised|hacked|stolen|confirmed|proven|proved|guaranteed?|intentional\w*|deliberate\w*)\b", re.I)
JUDGED = re.compile(r"\b(?:is|are|was|were|been)\s+(?:\w+\s+)?(?:un)?(?:approved|registered)\b", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+")
PART = re.compile(r"[,;:]\s|\b(?:and|but|because|so|since|while|although|after|which|who)\b", re.I)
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
    words = _plain(text).split()
    for i, w in enumerate(words):
        after = SMALL.get(words[i + 1], 1 if words[i + 1] == "one" else 99) if i + 1 < len(words) else 99
        if w in TENS:
            found.add((float(TENS[w] + (after if after < 10 else 0)), False))
        elif w in SMALL and not (i and words[i - 1] in TENS and SMALL[w] < 10):
            found.add((float(SMALL[w]), False))
    return found


def _foreign(text: str, cited: str) -> bool:
    """Characters that nobody sees, or letters that only look like Latin ones, could hide a name or a word from the check."""
    return any(ch not in cited and (unicodedata.category(ch) in ("Cf", "Cc", "Co", "Cn")
                                    or ch.isalpha() and not unicodedata.name(ch, "").startswith("LATIN")) for ch in text)


def _same(text: str) -> str:
    return _plain(text).strip()


def _months(text: str) -> set[str]:
    # "may" is usually the verb, so May only counts as a month next to a number
    text = ID.sub(" ", _with_words(text))
    return {m for m in MONTHS if re.search(r"\d May\b|\bMay \d" if m == "May" else rf"\b{m}\b", text)} | {
        d for d in DAYS if re.search(rf"\b{d}s?\b", text, re.I)}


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
        if _foreign(s.text, cited):
            return "contains hidden or foreign characters"
        if s.kind == "hypothesis" and not MAYBE.search(s.text):
            return "is a guess that is not worded as one"
        found = self._names(s.text, cited) or self._numbers(s.text, cited)
        quoted = {_same(q) for x in s.sources for q in SENTENCE.split(self.facts[x].text)}
        for sentence in SENTENCE.split(s.text):
            if _same(sentence) not in quoted:  # what a fact says word for word needs no further check
                found = found or self._meaning(sentence, s, cited)
        return found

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
        for pattern in (LARGE, RECENT):
            if other := {w.lower() for w in pattern.findall(text)} - {w.lower() for w in pattern.findall(cited)}:
                return f'says "{min(other)}", which its facts do not'
        return None

    def _meaning(self, sentence: str, s: Statement, cited: str) -> str | None:
        """One sentence. A guess may be bold as long as it is worded as a guess; everything else is held to the facts."""
        parts = PART.split(sentence)
        happened = ("presents a possible attack as something that happened"
                    if any(HAPPENED.search(p) and not IMAGINED.search(p) for p in parts) else None)
        if s.kind == "next-step":
            return happened or self._advice(parts, cited)
        if s.kind == "hypothesis" and MAYBE.search(sentence):
            return happened
        for word in SERIOUS.findall(sentence):
            stem = word.lower().removeprefix("un")
            if stem not in cited.lower():
                return f'uses a word like "{word.lower()}", which its facts do not'
        for stem in ("approv", "regist", "safe", "harmless", "secure"):
            if not _polarity(sentence, stem) <= _polarity(cited, stem):
                return "turns what its facts say about approval, registration or safety around"
        if happened:
            return happened
        if (said := _polarity(sentence, "reach")) and (there := _polarity(cited, "reach")) and not said <= there:
            return "turns what its facts say about what can be reached around"
        if any(self.facts[x].status == "simulated" for x in s.sources) and not IMAGINED.search(sentence):
            return "presents a simulation as a fact"
        return None

    def _advice(self, parts: list[str], cited: str) -> str | None:
        for part in parts:
            if IMAGINED.search(part):
                continue
            if m := CLAIMED.search(part):
                return f'claims something with the word "{m[0].lower()}", although it should only suggest a next step'
            if JUDGED.search(part) and not all(_polarity(part, x) <= _polarity(cited, x) for x in ("approv", "regist")):
                return "turns what its facts say about approval, registration or safety around"
        return None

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
