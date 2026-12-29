# Lesson 10: Finding out whether it works

**Files:** `backend/trusttrace/research/`, `api/research.py`, `frontend/src/components/research.tsx`, `docs/research/evaluation.md`

## The problem
A demo shows that something *can* work once. An experiment asks how often it works, compared with what, and it must be able to
say "no". One of our four claims did get a no.

## The files, in the order things happen
| File | Its job |
|---|---|
| `protocol.py` | The rules: which companies, which claims, what counts as success. Written before the first full run |
| `datasets.py` | Builds companies with known answers, adds random problems, damages records |
| `approaches.py` | The three rivals: fixed rules, graph, graph with time |
| `oracle.py` | A second program that answers "what is reachable?", to check the first |
| `measures.py` | Compares answers with the truth |
| `statistics.py` | Averages and intervals |
| `run.py` | Does it all, on several processor cores, and stores `results.json` |
| `report.py` | Turns the results into tables, so that no number is typed by hand |

## The ideas behind it
**Precision and recall.** Ten links are hidden. You report eight, and six are real. Recall is 6 of 10: how much you found. Precision
is 6 of 8: how much of what you said is true. Either one alone can be faked: report everything, or report one sure thing.

**A fair alert line.** A detector that always shouts is always first. So every approach may raise at most 5% false alarms, and
only then do we compare speed.

**Practice companies and exam companies.** The alert lines are chosen on seeds 1001 to 1010. The results come from seeds 1 to 30.
Choosing and measuring on the same companies would be like studying with the exam in your hand.

**No peeking into the future.** To ask "when would we have noticed?", `as_of` hides everything recorded after that day. Even
"this application was retired" must vanish if it happens later.

**The interval.** 30 companies are a sample. The bootstrap draws 30 of them again, with repeats, 2000 times, and watches how much
the average moves. The middle 95% of those averages is the interval.

**Paired differences.** Some companies are harder for everyone. Comparing two approaches within each company removes that.

## The claim that failed
We expected the drift score to notice slow accumulation first. It was about a week later than the rule "report every permission
without an approval". The reason is in `docs/research/evaluation.md`: guessed links give healthy identities a score, so the alert line must
be high, and small changes stay below it for a while.

Two tempting mistakes come next. One is to leave it out of the report. The other is to adjust the weights until it wins, on the same
companies. Then we would have measured our own patience, not the idea.

## Try this
1. Run `python -m trusttrace.research.run --check` in `backend`. It repeats everything and compares it with the stored results.
2. Open the **Research Lab** and switch the data to "Damaged records". Which numbers fall?
3. Under "Run your own experiment", take away 40% of the approvals. Who suffers most: fixed rules or the graph?
4. Change a weight in `config.py`, and run `python -m pytest tests/test_research_results.py`. What does the first test tell you?
   Change it back afterwards.

## Check yourself
1. Why do all three approaches get the rule "no owner"?
2. Why is 100% on complete data weaker evidence than 91% on damaged data?
3. Why must the engines never import anything from `research/` or `synth/`?

## Limits
Read "Limitations" in `docs/research/evaluation.md` before you quote a number. The short version: made-up data, by the same project that
built the detectors.
