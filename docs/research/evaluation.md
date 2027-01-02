# Evaluation

**In one paragraph:** On fictional companies with planted problems, following delegations finds things that fixed rules cannot
see, and choosing a fix by its side effects stops far less work than disabling an account. One of the four claims **failed**:
the trust drift score warns *later* about slow accumulation than a very simple rule does. Nothing here shows how TrustTrace
would do in a real company.

All numbers, with intervals: [evaluation-results.md](evaluation-results.md). That file is generated, never typed.

## Run it yourself

In `backend`:

```powershell
python -m trusttrace.research.run --check    # about three minutes: repeats everything, compares, changes nothing
python -m trusttrace.research.run            # the same, but stores the results
python -m trusttrace.research.report         # writes the tables
```

After storing new results, also refresh the website's samples: `python tests/test_workbench_samples.py`.

The same code gives the same numbers, except for the timing table. The results carry a fingerprint of the code. If the engines
change, a test fails and the Research Lab says that the results are old.

### Small experiments of your own
The Research Lab can measure up to five companies with the settings you choose, for example without a third of the approvals. In the
terminal: `python -m trusttrace.research.experiment_run --companies 3 --lost-approvals 33`. With the settings of the evaluation it must
give exactly the published values, and it says whether it does. These experiments are kept apart from the evaluation and decide none of
its claims.

## Method

**Approaches.** All see the same records.

| Name | What it is |
|---|---|
| `static` | Fixed rules, written separately: compare registry, approvals and logs line by line |
| `graph` | Follows delegations, tokens and shared trace ids, as things stand on the day of the review |
| `temporal` | Also uses timing between events, and scores change over time |

Four plain rules (unknown account, no owner, retired application, expired credential) are given to all three. Otherwise the
comparison would be won by a rule that anyone could add to a fixed list.

**Data.** `company` is the demo company. `random` adds problems and harmless look-alikes at random places. `damaged` also removes
15% of events, 30% of trace ids and 5% of approvals. The claims are judged on the last two, not on the company that the detectors
were developed with.

**Alert lines.** An approach that alarms about everything finds everything. So each one gets the lowest alert line that keeps
false alarms at 5% or less, chosen on 10 companies that are never measured. Then 30 other companies are measured, week by week.
Each weekly review sees only the records up to that day.

**Statistics.** The company is the unit: approaches are compared company by company, with a 95% bootstrap interval. The
rules for "supported" were written in `protocol.py` before the first full run and have not been changed.

**Reach** is judged by `oracle.py`, a second program that shares no code with the engines.

**Runtimes** depend on the computer and even on its power cable: the same code took about 1.8 times as long with the laptop on
battery. The stored runtimes are from a run on mains power while tests ran beside it. Read them as "how does it grow", not as "how fast is it".

**Measured again.** The Phase 1 audit corrected mistakes in the engines, so everything was calculated again on 29 December 2026 with
the same companies and the same rules for "supported". All four verdicts stayed the same, and most values did not move. The largest
change: with the website's alert line, new problems are reported after 29.8 days instead of 30.8.

The Phase 2 audit corrected them once more, and everything was calculated again on the same day. All verdicts stayed the same. Only the
recommended fix moved: it now stops or slows nothing in 77% of the cases instead of 75%, and removes 85.1% of the exposure instead of
85.6%. The cause is defect P2-008. It was found with a company made by hand, not by looking at these results. Still, these companies had
been measured before, so do not read the small gain as a separate success.

## What came out

| Claim | Result |
|---|---|
| H1: trace and timing evidence finds more hidden links than comparing the registry with logs | Supported, at a high price: about half of the links it reports are wrong |
| H2: following delegations finds inflated authority that direct checks miss | Supported, but the gain is about 9 percentage points |
| H3: adding up small changes detects slow accumulation sooner | **Not supported.** It was about a week slower |
| H4: choosing fixes by path and side effect disrupts less than disabling, for similar risk reduction | Supported. It removes about 15 points less exposure |

### H1: more links, many of them wrong
Timing raises the share of hidden links found from 69% to 96% on random data, while the share of correct reports falls from 100%
to 49%. Two jobs on one schedule look exactly like a caller and its helper. This is why TrustTrace labels such links *inferred*
and never turns them into permissions.

### H2: a small gain in the count, a large one in the explanation
Fixed rules already find 91% of inflated identities, because most of them hold or use something that nobody approved. They
miss authority that was inherited and never used. They can also never say where it came from (0% of routes), and see less than half
of the sensitive targets within reach.

### H3: why the drift score is late
We looked for the reason afterwards (before the audit), on the calibration companies, so this is an explanation and not a tested claim.

- At the end of the records, every healthy identity with a drift score had it because of guessed links: 261 of 910.
  To keep false alarms within 5%, the alert line had to rise to about 19.
- A first small unapproved permission often scores only 3 to 14. So the score waits for more, while the simple rule reports the
  first one at the next weekly review.
- In our data the simple rule rarely errs, because approvals are recorded cleanly. When 5% of approvals were missing, false
  alarms rose for all three, and the simple rule was still sooner.

With the website's alert line of 30, there are fewer false alarms (0.4%), but slow accumulation is reported after about 21 days.

**What follows:** use the drift score to *rank and explain*, not as the first alarm. Report each new unapproved permission directly.
Taking guessed links out of the alert score is a promising change. It has not been made: improving a detector on the companies
that measured it would make these results worthless. It needs new test companies.

### H4: smaller fixes
Disabling the identity removes all exposure and stops about two pieces of work. TrustTrace's choice removes 85% and stops 0.4
on average. In a quarter of the cases it still stops or slows something. "Similar" was defined beforehand as at most 20 points less;
with a limit of 10 points this claim would have failed.

### Evidence and time
All statements in the findings led to stored records that name the subject. This checks the link, not whether the
statement interprets the record correctly. Discovery takes about four times as long when the company doubles, because timing
compares every pair of machines. On one computer the stored run took about 0.09 s for 148 records and 18 s for 2,368. Earlier runs
of the same code took 0.05 s and 8 s. Power and other programs probably make the
difference; this was not examined.

## Scores of 100% that mean less than they seem
- **Inflation and routes on complete data.** The planted answers follow the same definition as the engine: "holds something nobody
  approved". With complete records, the engine must get this right. It shows that the program is correct, not that the idea
  works in reality. The damaged data says more.
- **Reach.** The two programs agree on every case, but both follow the same written rules. A mistake in those rules would stay hidden.
- **Intervals without width** on the demo company only say that the planted problems are the same in every copy.

## Limitations
- **The data is made up, by the same project that built the detectors.** This is the most important limit. Real logs are messier.
- One kind of company, about 150 records, 180 days. Problems were added at random, but we chose the kinds.
- `static` is our own version of fixed rules, not a commercial product. No real product was compared.
- "Disruption" is judged by TrustTrace's own idea of legitimate work, which the recommendation also aims at. That favours it.
  Whether people agree with that idea has not been tested.
- A healthy identity with a real undeclared link counts as healthy, so some of the "false alarms" are arguable.
- The damaged records are missing at random. An attacker would remove them on purpose.
- Four claims were tested without correcting for testing several at once.

## Not measured
- How often each AI model is stopped by the assistant's checker, and how often a wrong sentence gets through.
- Whether people decide better or faster with TrustTrace.
- Anything on real data.
