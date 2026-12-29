# Research validation

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** how accurate and how fast the core is. **Method:** `python -m tests.audit.measure` in `backend`, on 20 companies (seeds
100 to 119) that were not used while building. "Damaged" companies lack 15% of events, 30% of trace ids and 5% of
approvals. Everything here was measured; targets stand apart. Raw: [measurements](evidence/measurements.json).

## Accuracy

| | Complete records | Damaged records |
|---|---|---|
| Planted problems found (true positives) | 620 | 606 |
| Reported, but not planted (false positives) | 0 | 154 |
| Missed (false negatives) | 0 | 14 |
| Precision | 100.0% | 79.7% |
| Recall | 100.0% | 97.7% |
| Routes of permissions exactly right | 120 of 120 | 113 of 120 |
| Companies in which all expansions were exactly right | 20 of 20 | 16 of 20 |
| Links drawn on the map that are real | 94.1% | 94.0% |
| Planted hidden links found | 100.0% | 91.0% |
| Connections without a start or end; duplicates | 0; 0 | 0; 0 |

**Do not read 100% as "finds everything".** The planted answers and the rules come from the same project and share one definition. On
complete records this only shows that the program does what it says. The damaged column says more: 135 of the 154 false reports are
"unapproved permission", because an approval that is missing from the records looks like one that was never given (P1-024).

## Time and memory

| | Target | Measured |
|---|---|---|
| Building the graph of the demo company (148 items, 4,111 events), with discovery | below 1 s | 0.04 s |
| The story of one permission | below 50 ms | 0.43 ms |
| One question to the API | below 200 ms | 6 to 11 ms |
| **First question after a start** | below 200 ms | **221 ms, target missed** |

| Items | Events | Discovery | Graph | One story | Highest memory of discovery |
|---|---|---|---|---|---|
| 148 | 4,111 | 0.04 s | 1 ms | 0.4 ms | 0.4 MB |
| 296 | 8,222 | 0.16 s | 3 ms | 0.9 ms | 0.9 MB |
| 592 | 16,444 | 0.51 s | 8 ms | 1.8 ms | 2.0 MB |
| 1,184 | 32,888 | 2.22 s | 52 ms | 8.3 ms | 5.0 MB |

Discovery takes about four times as long when the company doubles (P1-027). Memory counts what Python requested during discovery, not
the whole program. API times are medians inside one process with SQLite, without a network.

## The four research claims
Calculated again on the corrected engines, with the rules for "supported" unchanged: H1, H2 and H4 supported, **H3 not supported**.
Method, numbers and limits: [evaluation](../../research/evaluation.md).

## Limitations
- Made-up data of one kind of company. Nothing was measured on real records, and no commercial product was compared.
- Times come from one laptop. On battery, the same work took about twice as long.
