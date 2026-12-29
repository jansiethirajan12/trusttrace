"""Which parts of the business depend on an application or on data? Follows the declared dependencies upwards."""

from __future__ import annotations

from collections import defaultdict

from ..domain import Node, World


def capabilities(world: World, resource: str) -> list[Node]:
    """Business services that need this resource, directly or through something else. The most critical first."""
    needed_by: dict[str, list[str]] = defaultdict(list)
    for d in world.dependencies:
        if d.since <= world.now:
            needed_by[d.target].append(d.source)
    seen, todo = {resource}, [resource]
    while todo:
        for source in needed_by[todo.pop()]:
            if source not in seen:
                seen.add(source)
                todo.append(source)
    services = [world.nodes[i] for i in seen if world.nodes[i].type == "business_service"]
    return sorted(services, key=lambda n: (-n.criticality, n.id))
