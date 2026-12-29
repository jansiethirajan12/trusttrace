"""Tiny hand-made companies for the audit. They share nothing with the generator, so its habits cannot hide a mistake."""

from datetime import UTC, datetime, timedelta

from trusttrace.domain import Approval, Delegation, Event, Grant, Node, Perm, World

NOW = datetime(2026, 1, 31, tzinfo=UTC)
READ, WRITE, ADMIN = (Perm("app:x", a) for a in ("read", "write", "admin"))


def day(n: float) -> datetime:
    """Day 0 is the start of the records, day 30 is now."""
    return NOW - timedelta(days=30 - n)


def grant(who: str, perm: Perm = READ, start: float = 0, end: float | None = None, id: str = "") -> Grant:
    return Grant(id or f"g-{who}-{perm}-{start}", who, perm, day(start), None if end is None else day(end))


def passes(id: str, parent: str, child: str, *scope: Perm, start: float = 0, end: float | None = None) -> Delegation:
    """Without a scope, everything the parent has is passed on."""
    return Delegation(id, parent, child, "scoped" if scope else "passthrough", day(start), frozenset(scope),
                      None if end is None else day(end))


def approve(who: str, *scope: Perm, by: str = "human:h", start: float = 0) -> Approval:
    return Approval(f"ok-{who}-{len(scope)}-{by}", who, by, frozenset(scope), day(start))


def use(who: str, perm: Perm = READ, at: float = 29, success: bool = True, **more) -> Event:
    return Event("", day(at), "service-log", "access", who, perm.resource, perm.action, success=success, **more)


def mint(parent: str, child: str, *scope: Perm, at: float = 10, success: bool = True) -> Event:
    return Event("", day(at), "token-service", "token.minted", parent, child, "delegate", success=success,
                 scope=frozenset(scope))


def company(grants=(), delegations=(), approvals=(), events=(), agents="abcdef", **more) -> World:
    nodes = {f"agent:{a}": Node(f"agent:{a}", "ai_agent", a, day(0), owner="human:h") for a in agents}
    nodes["human:h"] = Node("human:h", "human", "h", day(0))
    nodes["app:x"] = Node("app:x", "application", "x", day(0), criticality=5, owner="human:h")
    ordered = sorted(events, key=lambda e: e.ts)
    from dataclasses import replace
    return World(NOW, nodes, tuple(grants), tuple(delegations), more.pop("credentials", ()), tuple(approvals),
                 more.pop("dependencies", ()), (), tuple(replace(e, id=f"ev-{i}") for i, e in enumerate(ordered, 1)), **more)
