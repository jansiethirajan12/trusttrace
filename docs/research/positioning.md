# Positioning: what is and is not new

The parts of TrustTrace are not unprecedented. From general knowledge of the market (not a fresh survey;
check vendor documentation before quoting this):

| Area | Existing tools | Overlap |
|---|---|---|
| Attack paths | BloodHound, XM Cyber, cloud security platforms such as Wiz | Graph reachability, choke points |
| Access graphs and governance | Veza, SailPoint, Saviynt | Effective permissions, access reviews |
| Non-human identity security | Astrix, Oasis, Token Security | Discovery, ownership, stale credentials |
| Identity threat detection | Silverfort, CrowdStrike, Microsoft | Behavioural anomalies |

## The contribution being tested

Not a new component, but a connection: **authority lineage + temporal drift + operationally safe containment,
joined by one evidence chain.** Conventional IAM asks "what is granted?". Attack-path tools ask "what is reachable?".
TrustTrace also asks "who passed this authority on, did anyone approve it, and what legitimate work breaks if we remove it?"

"Authority Inflation", "Trust Drift Score" and "Trust Debt" are this project's own constructs, not industry standards.

## Hypotheses

- **H1** Combining trace and timing evidence finds more hidden relationships than comparing the registry with logs, at some cost in false positives.
- **H2** Following delegation lineage finds inflated authority that checking direct grants alone misses.
- **H3** Scoring change cumulatively detects gradual drift sooner than a per-change threshold.
- **H4** Choosing a fix by attack-path removal *and* workflow breakage disrupts less work than disabling the identity, for similar risk reduction.

**Result on fictional data:** H1, H2 and H4 were supported, H3 was **not**: the drift score was about a week slower than
a per-change rule. Read [evaluation.md](evaluation.md) for the numbers, the reasons and the limits.
