# Graph model

**Nodes:** human, ai_agent, sub_agent, service_account, cloud_workload, vendor, application, data_asset, business_service.
Something seen only in logs has `registered = False`.

**Relationships**

| Kind | Meaning |
|---|---|
| `owns` | a person is accountable for it |
| `delegates_to` | authority was passed on |
| `runs_as` | an application acts through this account |
| `holds_secret_of` | an application stores a credential of this identity |
| `depends_on` | it does not work without the other |
| `has_access` | the identity holds permissions there |
| `possible_link` | deduced from shared trace ids or timing |

Each has a source, target, first and last observation, confidence, a sentence of detail and the ids of its records.

| Status (how we know) | Class | Shown |
|---|---|---|
| `declared` in the registry, `observed` in logs | confirmed | always |
| `inferred` from patterns | inferred | always, with a confidence below 100% |
| `planned` by a project | hypothetical | only when asked for |

Results of a breach rehearsal are `simulated` and never become part of the graph. Because every relationship has a start and an
end, a historical view is simply "everything valid at time T".

**Five things about an agent that are easy to mix up**

| | Where it is |
|---|---|
| The lasting identity | `nodes` |
| One running copy of it | `agent_instances`, and the `instance` of an event |
| The credential it uses | `credentials`, and the `credential` of an event |
| The mandate it received | `delegations` and `approvals` |
| What it can really do | calculated from all of these, never stored |

**Permission** = (resource, action), for example `app:payments-core#admin`.

**Delegation** is either `passthrough` (the child gets everything the parent has) or `scoped` (the child gets a list).
A healthy delegation attenuates: the child gets less than the parent has, and only what was approved. `engine/attenuation.py`
names the two ways to fail: *excessive* (more than approved) and *expands authority* (more than the parent ever had).
