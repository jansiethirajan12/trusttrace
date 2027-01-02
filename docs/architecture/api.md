# API reference

Written by `python -m trusttrace.api.reference`. Do not edit it by hand; a test compares it with the code.

While the API runs, http://127.0.0.1:8000/docs shows every field and lets you try each request.

- Log in with `POST /auth/login` and send the token you get as `Authorization: Bearer TOKEN`.
- 401 means "log in first", 403 "your role may not do this", 422 "the request does not make sense".
- 503 means that the database, the stored company or the policy server is missing. There is then no result, not a guess.
- An unexpected error (500) contains a reference. An administrator finds it in the log and under `/status`.
- No request changes a real system. Simulations work on a copy.

## Login

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `POST /auth/login` | Swap a username and password for a token. | - | everybody |
| `POST /auth/logout` | End this login, and every other one of the same account. Older tokens are refused from now on. | - | viewer, analyst, admin |
| `GET /auth/me` | Who the token belongs to. | - | viewer, analyst, admin |

## Administration

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /users` | Everybody who can log in, without passwords. | - | admin |
| `POST /users` | Create a login. | - | admin |
| `PATCH /users/{username}` | Change a role or password, or disable a login. Older tokens stop working where that matters. | - | admin |
| `GET /audit` | Who did what, newest first. Pass the last id as `before` to read further back. | `limit` (optional), `before` (optional) | admin |

## Company

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /overview` | The company in a few numbers. | - | viewer, analyst, admin |
| `GET /graph` | Everything the Trust Universe screen draws, today or on an earlier date. The drift scores are always today's. | `at` (optional), `planned` (optional) | viewer, analyst, admin |
| `GET /graph/changes` | What appeared, disappeared or changed between two dates. | `since`, `until` (optional) | viewer, analyst, admin |
| `GET /issues` | Every problem that a rule detected, the most serious first, with its evidence and how sure it is. | `rule` (optional), `identity` (optional), `severity` (optional) | viewer, analyst, admin |
| `GET /issues/{id}` | One problem in full: the cited records in order of time, everything it touches, and what the business has at stake. | - | viewer, analyst, admin |
| `GET /delegations` | Who passed authority to whom, and whether each step hands on more than it may. The most serious first. | `identity` (optional) | viewer, analyst, admin |
| `GET /identities` | Search by part of the name, owner or purpose, by type, or for unregistered ones. Worst drift first. | `q` (optional), `type` (optional), `registered` (optional), `limit` (optional) | viewer, analyst, admin |
| `GET /identities/{id}` | One identity, and what is wrong with it. | - | viewer, analyst, admin |
| `GET /identities/{id}/instances` | The running copies of an agent, latest first. All of them share the agent's identity and power. | - | viewer, analyst, admin |
| `GET /identities/{id}/authority` | Authority DNA: every permission this identity really has, how it got there, and whether anyone approved it. | - | viewer, analyst, admin |
| `GET /identities/{id}/lineage` | The full story of one permission, step by step from its origin. | `resource`, `action` | viewer, analyst, admin |
| `GET /identities/{id}/drift` | How far it has moved from what was approved, week by week. | - | viewer, analyst, admin |
| `GET /identities/{id}/credentials` | Its credentials: where they are stored, when last used, and who else works with them. Never the secret itself. | - | viewer, analyst, admin |
| `GET /identities/{id}/behaviour` | What was approved for this identity next to what it holds and what it really did. | - | viewer, analyst, admin |
| `GET /debt` | All trust debt: how it grew week by week, what it consists of, who carries it, and what is worth fixing first. `if_ignored` continues today's problems without adding new ones. It is a calculation, not a forecast. | - | viewer, analyst, admin |
| `GET /evidence/{id}` | Any evidence id shown elsewhere can be opened here, so every claim can be checked at its source. | - | viewer, analyst, admin |

## Simulation

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `POST /simulations/rehearse` | If this identity were compromised, or one of its credentials stolen, what could be reached? | - | analyst, admin |
| `POST /simulations/containment` | Try every sensible fix on a copy and recommend the smallest effective one. | - | analyst, admin |
| `POST /simulations/fixes` | Try your own combination of fixes on a copy. | - | analyst, admin |

## Evidence

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /findings` | The recorded findings, newest first. | - | viewer, analyst, admin |
| `POST /findings` | The server investigates and records its own result. A caller cannot submit a finding of their own making. | - | analyst, admin |
| `GET /findings/{seq}` | One ledger entry, exactly as recorded. | - | viewer, analyst, admin |
| `GET /findings/{seq}/package` | The investigation package: the ledger entry, every record it cites, and whether the ledger is intact. | `format` (optional) | viewer, analyst, admin |
| `GET /ledger/verify` | Recalculates every hash. Pass a head hash you saved elsewhere to also detect a completely rebuilt ledger. | `expected_head` (optional) | viewer, analyst, admin |

## Change lab

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /projects` | The planned projects, each with its verdict. | - | viewer, analyst, admin |
| `GET /projects/{id}/assessment` | The pre-deployment trust assessment: what changes, which gates fail, what evidence is missing, what is safer. | - | viewer, analyst, admin |
| `POST /projects/{id}/assessment` | Recalculates the assessment and records it in the evidence ledger. | - | analyst, admin |
| `POST /simulations/change` | Assess your own plan. It is not stored. | - | analyst, admin |
| `POST /simulations/projects-together` | What would happen if all of these planned projects went live, and what does no single assessment show? | - | analyst, admin |

## Assistant

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /assistant` | Who writes the answers, and whether the facts leave this computer for that. | - | viewer, analyst, admin |
| `POST /assistant/answers` | Facts in, checked sentences out. The answer is not stored and can never become a finding. | - | analyst, admin |

## Research

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /research` | What was measured, how, and what came out. "pending" means that nothing has been measured. | - | viewer, analyst, admin |
| `GET /research/experiments` | The running experiment, if there is one, and the finished ones, newest first. | - | viewer, analyst, admin |
| `POST /research/experiments` | Starts an experiment. About 7 seconds per company, twice that if records are missing. One runs at a time. | - | analyst, admin |
| `GET /research/experiments/{id}` | One finished experiment with every single value. | - | viewer, analyst, admin |
| `GET /research/experiments/{id}/report` | The same as a readable report, with the command that repeats it. | - | viewer, analyst, admin |

## Snapshots

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /snapshots` | Latest state first. The current one is what every other screen shows. | - | viewer, analyst, admin |
| `POST /snapshots` | Generate a fictional company and store it. If it is the latest state, every screen shows it from then on. | - | admin |
| `GET /snapshots/verify` | Reads every stored source record again and compares each company with the hash made when it was stored. | - | viewer, analyst, admin |
| `GET /snapshots/compare` | What appeared, disappeared or changed, who gained power, and how drift and debt moved. | `before`, `after` | viewer, analyst, admin |

## Status

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /status` | Counts since the last start, and the latest errors. Look up a reference in the log to see its details. | - | admin |
| `GET /health` | Is the API running, and can it reach its database? | - | everybody |

## Governance

| Request | What it does | In the address | Who may |
|---|---|---|---|
| `GET /governance/organisations` | The organisations on record. | - | viewer, analyst, admin |
| `GET /governance/model` | The kinds of record, their fields, and how they may be connected. | - | viewer, analyst, admin |
| `GET /governance/{org}/records` | Every record with its owners, and all open questions. | - | viewer, analyst, admin |
| `POST /governance/{org}/records` | Register something new. It always starts at the first status of its kind. | - | analyst, admin |
| `GET /governance/{org}/records/{id}` | One record: fields, owners over time, connections, open questions and every change. | - | viewer, analyst, admin |
| `GET /governance/{org}/records/{id}/trace` | What trouble here could affect, and what this rests on, each with the shortest route. | - | viewer, analyst, admin |
| `POST /governance/{org}/records/{id}/changes` | Change what a record says. Its status, and decisions such as an approval, cannot be changed this way. | - | analyst, admin |
| `POST /governance/{org}/records/{id}/owner` | Name the person responsible from one day on. Earlier owners stay on record. | - | analyst, admin |
| `POST /governance/{org}/links` | Connect two records. Returns the first one. | - | analyst, admin |
| `POST /governance/{org}/links/{link}/end` | End a connection today. It is not deleted. Returns the record it started from. | - | analyst, admin |
