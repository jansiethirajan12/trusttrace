# TrustTrace

Discover hidden trust → reconstruct authority → rehearse compromise → find the safest containment → prove it.

A research prototype on fully fictional data. It recommends; it never changes a real system.

## Run it (Windows, Python 3.12)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m trusttrace.demo
.venv\Scripts\python -m trusttrace.watch
.venv\Scripts\python -m pytest
```

## Status

| Area | State |
|---|---|
| Synthetic company, discovery, Authority DNA, rehearsal, containment, evidence ledger, terminal demo | Working and tested |
| Trust drift, drift history, trust debt, terminal report | Working and tested |
| Change lab, database, API and login, OPA, workbench, AI assistant, PDF export, Docker Compose | Not built yet |
| Research experiments | Pending; no results are claimed |

## Read next

Start with the lessons in `docs/learn/`, then `docs/architecture.md`, `threat-model.md`, `graph-model.md` and `positioning.md`.

## Known limits

- Two unrelated jobs on the same schedule look like a hidden link. They are reported as low-confidence inferences.
- The planted problems are fairly easy to find, so high scores here say little about real environments.
- Weights are judgement calls (`backend/trusttrace/config.py`), not industry standards.
- The containment search is greedy, so it may miss a better combination of fixes.
- Undocumented work is protected if it recurs, even if it is unapproved. A patient attacker's activity could look like real work.
