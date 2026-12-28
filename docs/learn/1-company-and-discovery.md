# Lesson 1: The company and Discover

**Files:** `domain.py`, `synth/generator.py`, `engine/discovery.py`

## What happens
1. The generator invents Halden Freight: people, accounts, agents, applications and about 4,000 log events.
2. It hides problems inside, and writes them down in a separate answer key.
3. Discovery reads the registry and the logs. Anyone acting in the logs but missing from the registry is *unregistered*.
4. It then looks for hidden links between identities.

## Why it is built this way
- **Why an answer key?** Without one you can only say "it found something", never "it found 5 of 5".
  A test checks that no engine file mentions it.
- **Why a seed?** The same number always builds the same company, so anyone can repeat your result.
- **Why frozen data types?** Read-only data means a simulation cannot damage the original.

## Three kinds of evidence, strongest first
| Evidence | Meaning | Label |
|---|---|---|
| Token log | "A gave B a token", written down | observed, 100% |
| Shared trace id | The same request number on A's and B's actions, again and again | inferred, up to 95% |
| Timing | B acts seconds after A, too often for chance | inferred, up to 75% |

For timing we calculate the probability that chance alone explains it (a binomial tail). A tiny number rules out
*coincidence*, but not a *shared schedule*. One planted pair of jobs proves this by fooling the check every time.

An inferred link never gives anyone a permission in the model. A guess grants nothing.

## Try it
Run `python -m trusttrace.demo --seed 12`. Which lines change, and which stay the same? Why?

## Can you explain it?
Why is `ledger-sweeper` "observed" but `batch-runner-12` only "inferred"?
