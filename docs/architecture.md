# Architecture

TrustTrace asks one question: *does the authority that exists match the authority anyone approved,
and what is the smallest safe way to fix it when it does not?*

## Flow

```
registry (declared) ─┐
                     ├─> reconstruct ─> trust model ─┬─> Authority DNA ──┐
event logs (observed)┘    (discovery)   (time-aware) ├─> drift, debt ────┤
                                                     └─> breach rehearsal ┼─> findings ─> ledger ─> export
                                                           └─> containment┘
                                                                              API ─> workbench
ground truth ──> tests and experiments ONLY
```

Everything shares one `World` object, so a permission found by discovery is the *same* permission that
Authority DNA explains, rehearsal attacks and containment removes. There are no disconnected modules.

## Decisions

| Decision | Why |
|---|---|
| Engines are pure functions: data in, result out | Testable without a database; the same input always gives the same answer |
| Four provenance labels: declared, observed, inferred, simulated | A guess must never be read as a fact |
| Interventions build a modified copy of the world | A simulation cannot change the original, by construction |
| NetworkX, not Neo4j | A few hundred nodes fit in memory. Neo4j would add a second source of truth for no gain at this size |
| PostgreSQL for storage | Relational integrity for entities and append-only events |
| OPA for policy gates | Policy can change without editing engine code |
| No Redis | Nothing here is slow enough to need a queue |
| LLM explains, never decides | Findings come from rules and graph analysis; the LLM only words them, with citations |

## Layout

- `backend/trusttrace/domain.py`: vocabulary (nodes, grants, delegations, events)
- `backend/trusttrace/config.py`: every tunable weight, in one place
- `backend/trusttrace/synth/`: the fictional company and its ground truth
- `backend/trusttrace/engine/`: discovery, authority, attack, remediation, drift, history, debt
- `backend/trusttrace/ledger/`: hash-chained evidence
- `docs/learn/`: one lesson per step

## Status

Built: domain, synthetic company, discovery, Authority DNA, rehearsal, containment, ledger, drift, trust debt,
terminal demo and report.
Pending: database and migrations, API, OPA, workbench, assistant, change lab, experiments, Docker Compose.
