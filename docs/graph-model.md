# Graph model

**Nodes:** human, ai_agent, sub_agent, service_account, credential, application, database, data_asset, cloud_workload,
vendor, business_service, project, policy. An identity seen only in logs has `registered = False`.

**Relationships:** owns, created, delegates_to, authenticates_to, accesses, depends_on, communicates_with, controls,
approved_by, executes_on_behalf_of.

Each has a source, target, start, end, status (`declared`, `observed` or `inferred`), confidence, evidence and explanation.
Because of the start and end, a historical snapshot is simply "everything valid at time T".

**Permission** = (resource, action), for example `app:payments-core#admin`.

**Delegation** is either `passthrough` (the child gets everything the parent has) or `scoped` (the child gets a list).
A healthy delegation attenuates: the child gets the same or less, and only what was approved.
