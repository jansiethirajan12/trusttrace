# Research validation

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** are the answers right? **Method:** compare each engine with a second, simpler calculation on random small companies, then measure on
twenty companies (100 to 119) that played no part in writing the rules.

| Question | Compared with | Result |
|---|---|---|
| Who gains or loses reach by a plan? | Rehearsing everybody before and after | Same in every case |
| What happens only if several projects go live? | Comparing the full lists, and leaving out each project | Same in every case |
| Is a "safer version" ever worse? | Exposure and unapproved power of both | Never |
| Does a comparison read backwards give the opposite? | Comparing the two states in the other order | Always, after P3-007 |

In the deep run every rule was tried on up to 1,000 random companies.

## Plans and falsified sentences
[Raw data](evidence/plans-and-claims.json), made by `tests/audit/claims.py`.

| | Right |
|---|---|
| Verdict of the seven projects | 140 of 140 |
| Pairs of projects: is there a joint problem? | 420 of 420; only 20 of them have one |
| True sentences that the checker lets pass | 824 of 824 |
| Sentences with an invented incident, a wrong number or name, a turned-around approval, or a simulation told as fact | 3,239 of 3,239 stopped |

**Do not read this as "the assistant cannot be wrong".** The falsified sentences follow six simple recipes, and the checker was built with such
recipes in mind. A model that draws a wrong conclusion from right words is not caught (P3-008).

## The four research claims
The engines changed, so everything was calculated again. Apart from the table of runtimes, **not one number changed**. H3 is still **not**
supported. See the [evaluation](../../research/evaluation.md).

## Own experiments
With the settings of the evaluation, an experiment gives exactly the published values for the same companies. A test repeats this. The first
version compared complete and incomplete records with *different* alert lines, so two things had changed at once. This was corrected before
the first release.

## Limits
- The second programs follow the same written rules. A mistake in a rule stays hidden.
- One to five companies are few. An own experiment shows a direction, no more.
