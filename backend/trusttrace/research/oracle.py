"""A second, separately written answer to "what could be reached?". It exists to check the rehearsal, not to be fast.

It shares no code with engine/attack.py or engine/authority.py. If both make the same mistake, it stays hidden.
"""

from __future__ import annotations

from ..domain import World


def reachable_targets(world: World, start: str) -> set[str]:
    now = world.now
    grants = {(g.principal, *g.perm) for g in world.grants if g.granted_at <= now and (g.ended_at is None or now < g.ended_at)}
    links = [d for d in world.delegations if d.created_at <= now and (d.ended_at is None or now < d.ended_at)]

    def holds(who: str, resource: str, action: str, asked: frozenset[str] = frozenset()) -> bool:
        """Ask upwards: does someone above this identity pass the permission down to it?"""
        if (who, resource, action) in grants:
            return True
        for d in links:
            if d.child != who:
                continue
            listed = (resource, action) in d.scope
            if (resource, action) in d.beyond_parent or (
                    (listed or d.mode == "passthrough") and d.parent not in asked
                    and holds(d.parent, resource, action, asked | {who})):
                return True
        return False

    ends = {c.id: c.expires_at for c in world.credentials if c.expires_at}
    accepted_late = {e.credential for e in world.events if e.success and e.credential in ends and e.ts >= ends[e.credential]}
    resources = [n for n in world.nodes.values() if n.type in ("application", "data_asset")]
    owned, power, size = {start}, set(), -1
    while size != len(owned) + len(power):
        size = len(owned) + len(power)
        for n in resources:
            for action in ("admin", "deploy", "write", "read"):
                if any(holds(who, n.id, action) for who in owned):
                    power.add((n.id, action))
            if {(n.id, "admin"), (n.id, "deploy")} & power:
                power.add((n.id, "write"))
                if n.runs_as:
                    owned.add(n.runs_as)
            if (n.id, "write") in power:
                power.add((n.id, "read"))
        owned |= {c.subject for c in world.credentials if (c.stored_in, "admin") in power
                  and (c.expires_at is None or c.expires_at > now or c.id in accepted_late)}
        owned |= {d.child for d in links if d.parent in owned}

    data = {n.id for n in resources if n.data_class in ("confidential", "restricted") and (n.id, "read") in power}
    services = {d.source for d in world.dependencies if (d.target, "write") in power
                and world.nodes[d.source].type == "business_service" and world.nodes[d.source].criticality >= 4}
    return data | services
