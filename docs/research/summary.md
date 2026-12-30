# Research summary

**Question:** companies know which permissions they granted. Do they gain something if they also follow how authority was passed on, how it changed
over time, and what a fix would stop?

**Short answer, for made-up companies:** yes for finding hidden links, for finding inherited authority and for choosing a fix. **No** for warning
earlier about slow change. Nothing here says how this would go in a real company.

## What was compared
Three programs looked at the same records: **fixed rules** that compare lists, a **trust graph** that follows delegations, and the
**trust graph with time** that also uses timing and lets changes add up. For fixes, "disable the identity" was compared with TrustTrace's
suggestion.

A generator invented 30 companies of about 150 records and planted problems and harmless look-alikes at random places. The measurement was repeated
with 15% of the log lines, 30% of the trace ids and 5% of the approvals missing. The alert lines were chosen on ten other companies. What counts as "supported"
was written down before the first full run.

## Results

Averages over the 30 companies with random problems:

| Claim | Measured | Simple way | TrustTrace | Result |
|---|---|---|---|---|
| H1: trace and timing evidence finds more hidden links | Hidden links found | 33.1% | 96.2% | supported |
| | Reported links that are real | 100.0% | 48.5% | |
| H2: following delegations finds more inflated authority | Inflated identities found | 91.2% | 100.0% | supported |
| H3: adding up small changes warns sooner | Days until the alert, slow accumulation | 4.8 | 12.0 | **not supported** |
| H4: choosing a fix by its side effects stops less work | Pieces of work stopped | 2.0 | 0.4 | supported |
| | Exposure removed | 100.0% | 85.1% | |

With missing records, all four verdicts were the same.

## How to read them
- **H1 has a price.** About half of the extra links are wrong: two jobs on one schedule look like a caller and its helper. So such links are called
  "inferred" and never grant a permission in the model.
- **H2 is a small gain in the count.** The larger gain is the explanation: fixed rules never showed by which route a permission arrived.
  The 100% shows that the program follows its own definition on complete records, not that it would find everything elsewhere.
- **H3 failed.** The score has to wait until enough has added up, while a simple rule reports the first unapproved permission at the next
  weekly review. So the score is used to rank and explain, not as the first alarm.
- **H4 is a trade.** Less work stops, and about 15 points of exposure remain.

## Main limits
1. The same project made the companies, the detectors and the answer key.
2. The simple way is my own version of fixed rules, not a product that can be bought.
3. "Work stopped" follows TrustTrace's own idea of legitimate work, which the suggestion also aims at. This favours it.
4. No person has tested whether decisions become better or faster.

## What would make this more convincing
1. Companies and planted problems designed by **somebody else**. This matters most.
2. An alert score without guessed links, measured on companies that nobody has looked at.
3. A test with people: the same case with and without TrustTrace.
4. Counting how often real language models get a wrong conclusion past the assistant's checker.

## Check it
`python -m trusttrace.research.run --check`, in the `backend` folder, repeats everything in about three minutes and compares it with the stored results. More:
[method and discussion](evaluation.md), [all tables](evaluation-results.md), [what is and is not new](positioning.md).
