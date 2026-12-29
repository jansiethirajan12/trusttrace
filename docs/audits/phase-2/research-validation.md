# Research validation

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** are the answers right, and is the recommended fix a good one? **Method:** compare each engine with a second, simpler
calculation, on random small companies. In the deep run every rule was tried on up to 1,500 of them.

| Question | Compared with | Result |
|---|---|---|
| What can be reached? | `research/oracle.py`, a program that shares no code with the engine | Same in every case |
| When did unapproved power begin and end? | Asking who holds what on 21 dates | Same in every case, after P2-001 |
| Which points does every route pass? | Closing each position in turn and searching again | Same in every case |
| Is a harmless fix of one or two changes overlooked? | Trying the ones and pairs | None, after P2-008 |

## How good is the search for a fix?
`tests/audit/search.py` tries every combination of up to three harmless fixes, on six generated companies that were not used before.

| | |
|---|---|
| Rehearsals with something at risk | 132 |
| Of these, a harmless and effective fix exists | 54 |
| The search found one that leaves no more exposure | 54 of 54 |
| It used more changes than half the effect would need | 6 |
| Only a fix that disturbs some work exists | 78 |

So in more than half of the cases a person has to weigh the cost. [Raw data](evidence/fix-search.json).

The first version of this measurement also found 100%, although the search had a blind spot (P2-008). The generated companies simply do
not contain that situation. Only a company made by hand showed it.

## The four research claims
Everything was calculated again. All verdicts stayed the same; H3 is still **not** supported. The recommended fix now disturbs less
work (0.75 instead of 0.80 points on average) and removes slightly less exposure (85.1% instead of 85.6%). See the
[evaluation](../../research/evaluation.md).

## Speed
On the demo company the engines need about 3 ms for a rehearsal and at most about 0.1 s for a fix ([measured](evidence/response-times.txt)).
Through the API the slowest search took 0.6 s.

## Limits
- The second programs follow the same written rules. A mistake in a rule stays hidden.
- "Harmless" is TrustTrace's own idea: it breaks no work that is documented or visible in the logs.
- The weights of exposure, drift and debt are our own choice, not a measurement. No real incident was compared.
