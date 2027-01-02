# Architecture

TrustTrace asks one question: *does the authority that exists match the authority anyone approved,
and what is the smallest safe way to fix it when it does not?*

## Flow

```
registry (declared) ─┐
                     ├─> reconstruct ─> trust model ─┬─> Authority DNA ──┐
event logs (observed)┘    (discovery)   (time-aware) ├─> drift, debt ────┤
                                                     └─> breach rehearsal ┼─> findings ─> ledger ─> export
                                                           └─> containment┘       └──> facts ─> writer ─> checker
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
| PostgreSQL for storage | Relational integrity for entities; triggers make the ledger and audit log append-only |
| The company is stored as whole snapshots, never edited | Results can be cached safely, and stored states can be compared |
| Events have no foreign keys to identities | Unknown identities in the logs are evidence and must not be rejected |
| The browser talks only to the website's server | The login token stays in an HttpOnly cookie, and the API needs no cross-site access |
| Screens calculate no security result | One place to test the logic; the website cannot disagree with the engines |
| The website is tested on stored, real API answers | A changed API breaks a test, not the website |
| Each stored company has a hash of its records; if they differ, there is no answer | An altered record must not lead to a finding that looks sound |
| A finding stores the hash of every record it cites | The ledger then covers the evidence as well as the conclusion |
| All rules live in `engine/detections.py`, and severities and limits in `config.py` | Website, API, assistant and ledger cannot report different problems |
| A detection says what its confidence rests on and what would make it wrong | A number alone cannot be questioned |
| Tokens hold no role | Role changes and disabled accounts take effect on the next request |
| A planned change is assessed by running the existing engines on a changed copy | No second set of security rules that could disagree |
| Security gates instead of one score | Every verdict can be traced to a named rule and a reason |
| The API only calls engines | Terminal, API and website cannot give different answers |
| Several planned projects are applied to one copy, and compared with each project alone | Two harmless changes can open a route together. Leaving each one out in turn shows which ones it takes |
| OPA for the security gates | The engine finds facts, the policy judges them, so rules can change without a new release |
| No verdict when OPA is unreachable | Falling back to other rules would hide that the chosen policy was not applied |
| The built-in gates stay, and a test compares them with the OPA file | The terminal and most tests need no server, and the two cannot drift apart unnoticed |
| User roles are checked in Python, not OPA | Four fixed permissions that never vary; a policy server would add a way for logins to fail |
| An assessment records who judged it, with a hash of the policy | Rules change, so an old verdict must name the rules it came from |
| A package holds the source records and can be checked offline | The person who has to believe a finding usually has no access |
| Logs show address patterns and usernames, never addresses, input or error texts to visitors | A log file is copied and shared more easily than a database |
| FastAPI's own tracing is switched off | It records full addresses and error texts |
| Own experiments run in a process of their own, without passwords | It works with the right answers of the made-up companies, which must not mix with what the API answers. It can also be stopped |
| Finished experiments can never be deleted | Nobody can keep only the results they like |
| No Redis | Nothing here is slow enough to need a queue |
| LLM explains, never decides | Findings come from rules and graph analysis; the LLM only words them, with citations |
| Ordinary code checks every assistant sentence against the facts it cites | A model cannot be trusted to check itself, and code cannot be persuaded |
| The assistant works without a model; models are optional and interchangeable | Free and private by default, and no dependence on one maker |
| Assistant answers are not stored and cannot be recorded as findings | The ledger holds only what the engines calculated |

The register of the bank has its own page with its own decisions: [enterprise register](enterprise-register.md). So do [access governance](access-governance.md), [technology risk](technology-risk.md) and [control assurance](control-assurance.md).

## Layout

- `backend/trusttrace/domain.py`: vocabulary (nodes, grants, delegations, events)
- `backend/trusttrace/config.py`: every tunable weight, in one place
- `backend/trusttrace/synth/`: the fictional company and its ground truth
- `backend/trusttrace/seeding.py`: the only place where the generator meets the database
- `backend/trusttrace/engine/`: discovery, authority, attenuation, detections, records (evidence by id), capability, attack, remediation, drift, history, debt,
  change (before/after), together (several changes), gates, safer, snapshots (two stored states), graph (any date), behaviour (approved against used)
- `backend/trusttrace/governance/`: the register of Halden Bank: vocabulary, tables, changes, what follows from what, open questions
- `backend/trusttrace/governance/access/`: roles, access, requests, reviews, separate duties; joining, moving and leaving
- `backend/trusttrace/governance/risk/`: the risk method, assessments, treatments, and what does not fit
- `backend/trusttrace/governance/controls/`: control tests, the two conclusions, evidence under review, and repairs
- `backend/trusttrace/assistant/`: facts, the writers (built-in, Ollama, Claude) and the checker
- `backend/trusttrace/ledger/`: hash-chained evidence, investigation packages, PDF
- `backend/trusttrace/policy/` and `policies/`: the OPA client, and the rules it asks for
- `backend/trusttrace/observe.py`, `tracing.py`: logs, error references, counters, traces
- `backend/trusttrace/research/`: the evaluation: protocol, data, rival approaches, measures, stored results, and small experiments of your own
- `backend/trusttrace/db/`: tables, migrations, snapshots, append-only records
- `backend/trusttrace/auth/`: accounts, roles, passwords, tokens
- `backend/trusttrace/api/`: login guard, company views, simulations, findings, assistant, research results and experiments
- `frontend/src/app/`: pages, plus the small server that keeps the login token (`session/`, `api/`)
- `frontend/src/components/`: the fifteen screens and their shared parts
- `frontend/src/samples/`: real API answers that the website is tested with
- `docs/architecture/`, `docs/threat-model/`, `docs/research/`: how it is built, what it defends against, how well it works
- `docs/learn/`: one lesson per step
- `docs/audits/`: the gap register (`gaps.toml`), the audit pages written from it, and the roadmap
- `docs/audits/phase-1/`: the audit of the core: reports, findings register, exit report; its tests are in `backend/tests/audit/`
- `docs/audits/phase-2/`: the same for rehearsal, containment, drift and debt
- `docs/audits/phase-3/`: the same for the change lab, the evidence, the assistant and the Research Lab

## How a breach is rehearsed
An attacker's position is written as `system|what is held`, for example `app:payments-core|admin`. Six rules (`RULES` in
`engine/attack.py`) connect the positions; five of them can be switched off for a rehearsal, to see what each one adds.

| Question | How it is answered | Limit |
|---|---|---|
| What can be reached? | Everything connected to the start | Exact, under the rules |
| Which routes? | A list, up to 2,000 routes of up to 14 steps | Says so when more than 2,000 exist. Every target has at least one route |
| Where must every route pass? | Dominators, a standard idea from graph theory | Exact |
| What else would suffer? | Declared dependencies, followed backwards | Only what somebody declared |
| What is the smallest safe fix? | Add the best harmless fix until nothing helps; if that fails, start with all harmless fixes and drop the needless ones | Not guaranteed to be the best |

The attacker may hold the whole identity or only one stolen credential. Replacing a credential helps only against the second.

## How drift and debt remember
Power changes only on days when a grant, a delegation or an approval begins or ends. The drift engine asks who holds what on each of
those days, and records when unapproved power began *and when it ended*. A solved problem costs nothing from that day on, but stays
in the history of the score and of the debt.

## Status

Built: domain, synthetic company, discovery, Authority DNA, rehearsal, containment, ledger, drift, trust debt,
terminal demo and report, database and migrations, API, login and roles, change lab, workbench,
assistant, experiments, enterprise register, access governance, technology risk, control assurance, snapshot comparison, investigation packages, OPA gates, logging and tracing, Docker Compose.
