"""Follows connections: what could be affected if something is wrong here, and what does this rest on?"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .model import Link, Register


@dataclass(frozen=True)
class Step:
    link: Link
    against: bool  # the sentence has to be read from its end: `target` comes first on this route


@dataclass(frozen=True)
class Reached:
    id: str
    steps: tuple[Step, ...]  # the shortest route, starting at the record that was asked about

    @property
    def certain(self) -> bool:
        """A route is only as good as its weakest part."""
        return all(s.link.basis != "inferred" for s in self.steps)


def trace(register: Register, start: str, upstream: bool = False) -> list[Reached]:
    """Everything that trouble at `start` could reach. With `upstream` everything from which trouble could come.

    Prefers a route without guesses. Only if there is none, a route with a guess is shown, and marked.
    """
    steps: dict[str, list[tuple[str, Step]]] = {}
    for link in register.links:
        if not register.relation(link).carries:
            continue
        forward = register.relation(link).forward != upstream
        here, there = (link.source, link.target) if forward else (link.target, link.source)
        steps.setdefault(here, []).append((there, Step(link, not forward)))
    found: dict[str, Reached] = {}
    for guesses in (False, True):
        seen, queue = {start}, deque([Reached(start, ())])
        while queue:
            at = queue.popleft()
            for id, step in steps.get(at.id, ()):
                if id in seen or (step.link.basis == "inferred" and not guesses):
                    continue
                seen.add(id)
                reached = Reached(id, (*at.steps, step))
                found.setdefault(id, reached)
                queue.append(reached)
    return sorted(found.values(), key=lambda r: (len(r.steps), r.id))
