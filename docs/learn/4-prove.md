# Lesson 4: Prove

**Files:** `engine/findings.py`, `ledger/chain.py`

## What happens
Each finding is stored with separate sections: `observed`, `inferred`, `calculated` and `simulated`, plus its assumptions.
Nobody can mistake a simulation for a fact, and evidence ids point back to real log events.

It then goes into the ledger. A *hash* is a fingerprint: change one character and it is completely different.
Each entry's hash includes the previous entry's hash:

```
entry 1 --hash--> entry 2 --hash--> entry 3
```

Edit entry 1 and it no longer matches its own hash; recompute that hash and entry 2 no longer matches.

## Why "tamper-evident" and not "tamper-proof"
Someone who can rewrite the *whole* file can recompute every hash, and the chain will look fine.
The defence is to keep a copy of the last hash somewhere else. `test_a_full_rewrite_is_caught_only_by_the_saved_head`
shows both halves of this.

## Try it
Run the demo, open `backend/out/ledger.json` and change one word. Then, from `backend`:

```powershell
.venv\Scripts\python -c "from trusttrace.ledger.chain import Ledger; print(Ledger.loads(open('out/ledger.json').read()).verify())"
```

## Can you explain it?
Why sort the keys before hashing?
