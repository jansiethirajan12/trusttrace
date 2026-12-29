"""DETECT: every rule that can report a problem, in one list, so nothing is found but never shown.

Each detection says what was seen, which records show it, how sure we are and why, and whom it affects.
Confidence is about the EVIDENCE, not about how bad the problem is. That is the severity, and it is set in config.py.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..config import Config
from ..domain import Event, Perm
from .attenuation import check_delegations, names
from .authority import Authority, approvals_for, circular_trust, effective_authority
from .debt import dormant_credentials
from .discovery import Discovery
from .drift import lifecycle_signals, ownership_signals

RULES = {
    "unregistered-identity": "An identity that the registry does not know",
    "unregistered-application": "An application that the registry does not know",
    "no-owner": "Nobody is accountable",
    "unclear-owner": "The registered owner is not a known person",
    "ungoverned-owner-change": "Ownership moved without approval",
    "orphaned-account": "The account of a retired application still works",
    "dormant-credential": "A credential that nobody seems to use",
    "expired-credential": "A credential used after its expiry date",
    "credential-misuse": "An identity acting with somebody else's credential",
    "runtime-mismatch": "Activity from a running copy that does not belong to this agent",
    "unexpected-connection": "Access that no permission on record explains",
    "undeclared-delegation": "Authority handed on without a declaration",
    "circular-trust": "Identities that delegate to each other in a loop",
    "deep-delegation": "Authority passed on through too many hands",
    "authority-expansion": "A delegation gives more than the parent had",
    "excessive-delegation": "A delegation gives more than was approved",
    "unapproved-permission": "A permission on record that nobody approved",
    "permission-accumulation": "Unapproved permissions collected one by one",
    "self-approval": "An approval that an identity gave itself",
}


@dataclass(frozen=True)
class Detection:
    rule: str
    subject: str
    detail: str
    evidence: tuple[str, ...]
    confidence: float
    why: str  # what the confidence rests on, and what would make this wrong
    severity: str
    affected: tuple[str, ...]  # identities, applications and data involved, the subject first
    first_seen: datetime | None
    last_seen: datetime | None

    @property
    def id(self) -> str:
        """Stays the same as long as the problem and its first record do, so an address can point to it."""
        text = "|".join((self.rule, self.subject, *self.evidence[:1]))
        return f"D-{hashlib.sha256(text.encode()).hexdigest()[:12]}"


def detect(found: Discovery, cfg: Config | None = None, authority: Authority | None = None) -> list[Detection]:
    cfg = cfg or Config()
    return _Detector(found, cfg, authority or effective_authority(found.world)).run()


class _Detector:
    def __init__(self, found: Discovery, cfg: Config, authority: Authority):
        self.found, self.world, self.cfg, self.authority = found, found.world, cfg, authority
        self.out: list[Detection] = []
        self.when = {e.id: e.ts for e in self.world.events}
        self.uses: dict[str, list[Event]] = defaultdict(list)
        self.reach: dict[str, set[str]] = defaultdict(set)
        for e in self.world.events:
            self.uses[e.actor].append(e)
            if e.type == "access" and e.success:
                self.reach[e.actor].add(e.target)

    def add(self, rule: str, subject: str, detail: str, evidence, why: str, *, confidence: float = 1.0,
            affected=(), first: datetime | None = None) -> None:
        evidence = tuple(dict.fromkeys(evidence))
        times = [self.when[i] for i in evidence if i in self.when]
        self.out.append(Detection(
            rule, subject, detail, evidence, round(confidence, 2), why, self.cfg.detection_severity[rule],
            tuple(dict.fromkeys((subject, *affected))), first or min(times, default=None), max(times, default=None)))

    def run(self) -> list[Detection]:
        self.registry()
        self.credentials()
        self.runtime()
        self.connections()
        self.delegations()
        self.permissions()
        order = ("high", "medium", "low")
        return sorted(self.out, key=lambda d: (order.index(d.severity), d.rule, d.subject, d.detail))

    # --- who exists, and who answers for it -----------------------------
    def registry(self) -> None:
        why = {
            "unregistered-identity": "The logs name it directly. Wrong only if the copy of the registry is incomplete.",
            "no-owner": "The registry has the entry, and its owner field is empty.",
            "orphaned-account": "The application is marked as retired, and the logs show its account acting. "
                                "Wrong if the application was retired only on paper."}
        for i in self.found.issues:
            self.add(i.rule, i.subject, i.detail, i.evidence or (i.subject,), why[i.rule],
                     affected=sorted(self.reach[i.subject]))
        for n in self.world.nodes.values():
            if n.type in ("application", "data_asset") and not n.registered:
                calls = [e for e in self.world.events if e.target == n.id]
                self.add("unregistered-application", n.id, f"named in {len(calls)} log events, not in registry",
                         [e.id for e in calls], "The logs name it directly. Wrong only if the copy of the registry is "
                         "incomplete.", affected=sorted({e.actor for e in calls}))
            owner = self.world.nodes.get(n.owner) if n.owner else None
            if n.owner and (owner is None or owner.type != "human" or owner.status != "active"):
                self.add("unclear-owner", n.id, f"{n.owner} is registered as owner, but is not an active person", (n.id,),
                         "Read directly from the registry.", affected=(n.owner,))
        for s in ownership_signals(self.world, self.cfg):
            if s.kind == "ungoverned-owner-change":
                self.add(s.kind, s.identity, s.detail, s.evidence,
                         f"The registry log shows the change, and no approval followed within "
                         f"{self.cfg.owner_change_grace_days} days. Wrong if approvals are recorded elsewhere.", first=s.start)

    # --- credentials and running copies ---------------------------------
    def credentials(self) -> None:
        for item in dormant_credentials(self.world, self.cfg):
            seen = self.world.nodes[item.identity].monitored
            self.add(item.kind, item.identity, item.detail, item.evidence,
                     f"Only as reliable as the logs: {seen:.0%} of this identity's activity is monitored. "
                     "It may be used where nobody looks.", confidence=min(0.95, seen), first=item.opened)
        for s in lifecycle_signals(self.world):
            if s.kind == "expired-credential":
                self.add(s.kind, s.identity, s.detail, s.evidence, "The expiry date is on record, and the logs show later use.",
                         affected=sorted(self.reach[s.identity]), first=s.start)
        subject = {c.id: c.subject for c in self.world.credentials}
        borrowed: dict[tuple[str, str], list[Event]] = defaultdict(list)
        for e in self.world.events:
            if e.credential and subject.get(e.credential, e.actor) != e.actor:
                borrowed[(e.actor, e.credential)].append(e)
        for (actor, cred), events in borrowed.items():
            self.add("credential-misuse", actor, f"acted {len(events)} times with {cred}, which belongs to {subject[cred]}",
                     (cred, *(e.id for e in events)), "The log line names both the actor and the credential. "
                     "Wrong if the log takes the actor's name from somewhere unreliable.",
                     affected=(subject[cred], *sorted({e.target for e in events})))

    def runtime(self) -> None:
        """An agent and one running copy of it are different things. Here the copies are compared with the inventory."""
        known = {i.id: i for i in self.world.instances}
        strange: dict[tuple[str, str, str], list[Event]] = defaultdict(list)
        for e in self.world.events:
            node = self.world.nodes[e.actor]
            if not e.instance or not node.registered:
                continue  # an unregistered agent is reported as such; its copies cannot be on record either
            copy = known.get(e.instance)
            problem = ("which the inventory does not know" if copy is None
                       else f"which belongs to {copy.agent}" if copy.agent != e.actor
                       else "outside the time in which it was running" if not copy.active(e.ts) else "")
            if problem:
                strange[(e.actor, e.instance, problem)].append(e)
        for (actor, instance, problem), events in strange.items():
            self.add("runtime-mismatch", actor, f"acted {len(events)} times through {instance}, {problem}",
                     [e.id for e in events], "The log line names the running copy. Wrong if the inventory is incomplete.",
                     affected=sorted({e.target for e in events}))

    # --- connections and delegations --------------------------------------
    def connections(self) -> None:
        hidden: dict[tuple[str, str], list] = defaultdict(list)
        for g in self.world.grants:
            if g.basis == "observed":
                hidden[(g.principal, g.perm.resource)].append(g)
        for (who, what), grants in hidden.items():
            actions = {g.perm.action for g in grants}
            calls = [e.id for e in self.uses[who]
                     if e.target == what and e.action in actions and e.success and e.type == "access"]
            self.add("unexpected-connection", who, f"used {names(g.perm for g in grants)} {len(calls)} times, "
                     "and no grant or delegation explains it", calls,
                     "The calls succeeded, so the access is real. Wrong if the list of grants is incomplete.", affected=(what,))

    def delegations(self) -> None:
        by_id = {d.id: d for d in self.world.delegations}
        for loop in circular_trust(self.world):
            pairs = set(zip(loop, [*loop[1:], loop[0]], strict=True))
            ids = [d.id for d in self.world.delegations if (d.parent, d.child) in pairs and d.active(self.world.now)]
            self.add("circular-trust", min(loop), " -> ".join([*loop, loop[0]]), ids,
                     "Read directly from the delegations in force. In a loop nobody can say who gave the authority first.",
                     affected=loop, first=max((by_id[i].created_at for i in ids), default=None))
        for c in check_delegations(self.world, self.authority):
            d = c.delegation
            proof = (d.id, *d.evidence)
            if d.status == "observed":
                self.add("undeclared-delegation", d.child, f"{d.parent} issued it a token for {names(d.scope)}", proof,
                         "The token service logged it. Wrong only if the registry of delegations is incomplete.",
                         affected=(d.parent, *sorted({p.resource for p in d.scope})), first=d.created_at)
            if c.beyond_parent:
                self.add("authority-expansion", d.child, f"{d.parent} handed on {names(c.beyond_parent)} without ever "
                         "holding it", proof, "Calculated from all grants on record. Wrong if a grant to the parent is missing "
                         "there.", affected=(d.parent, *sorted({p.resource for p in c.beyond_parent})), first=d.created_at)
            if c.unapproved:
                self.add("excessive-delegation", d.child, f"received {names(c.unapproved)} from {d.parent}, "
                         "and nobody approved that", proof, "Calculated from grants, delegations and approvals on record. "
                         "Wrong if an approval is missing there.",
                         affected=(d.parent, *sorted({p.resource for p in c.unapproved})), first=d.created_at)
        deepest: dict[str, tuple] = {}
        for who, perms in self.authority.items():
            for h in perms.values():
                if len(h.delegations) > self.cfg.max_delegation_depth and len(h.delegations) > len(deepest.get(who, ((),))[0]):
                    deepest[who] = (h.delegations, h.chain)
        for who, (ids, chain) in deepest.items():
            self.add("deep-delegation", who, f"its authority passed through {len(ids)} delegations: {' -> '.join(chain)}", ids,
                     f"Counted from the delegations in force. The limit of {self.cfg.max_delegation_depth} is our own choice.",
                     affected=chain)

    # --- permissions ------------------------------------------------------
    def permissions(self) -> None:
        now, direct = self.world.now, defaultdict(list)
        for g in self.world.grants:
            if g.basis == "declared" and g.active(now) and approvals_for(self.world, g.principal, g.perm) is None:
                direct[g.principal].append(g)
        for who, grants in direct.items():
            perms: set[Perm] = {g.perm for g in grants}
            touched = sorted({p.resource for p in perms})
            ids = [g.id for g in grants]
            self.add("unapproved-permission", who, f"holds {names(perms)} without a valid approval", ids,
                     "Compared with the approvals on record. Wrong if an approval is missing there.",
                     affected=touched, first=min(g.granted_at for g in grants))
            days = sorted({g.granted_at.date() for g in grants})
            if len(days) >= self.cfg.accumulation_min_steps and \
                    days[-1] - days[0] >= timedelta(days=self.cfg.accumulation_min_days):
                self.add("permission-accumulation", who, f"collected {len(perms)} unapproved permissions on {len(days)} "
                         f"different days, from {days[0]:%d %b %Y} to {days[-1]:%d %b %Y}", ids,
                         "Counted from the dates of the grants. What counts as accumulation is our own choice.",
                         affected=touched, first=min(g.granted_at for g in grants))
        for a in self.world.approvals:
            if not a.counts:
                self.add("self-approval", a.subject, f"approved {names(a.scope)} for itself", (a.id,),
                         "The approval names the same identity as subject and approver.",
                         affected=sorted({p.resource for p in a.scope}), first=a.granted_at)
