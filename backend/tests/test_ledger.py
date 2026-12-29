from dataclasses import replace

from trusttrace.engine.findings import investigate
from trusttrace.engine.records import source_records
from trusttrace.ledger.chain import Ledger


def filled() -> Ledger:
    ledger = Ledger()
    for i in range(3):
        ledger.append({"n": i}, "2026-12-01")
    return ledger


def test_clean_ledger_survives_saving_and_loading():
    ledger = filled()
    assert Ledger.loads(ledger.dumps()).verify(ledger.head)[0]


def test_edit_delete_and_reorder_are_detected():
    edited, deleted, swapped = filled(), filled(), filled()
    edited.entries[1] = replace(edited.entries[1], payload={"n": 99})
    del deleted.entries[1]
    swapped.entries[0], swapped.entries[1] = swapped.entries[1], swapped.entries[0]
    assert not any(x.verify()[0] for x in (edited, deleted, swapped))


def test_a_full_rewrite_is_caught_only_by_the_saved_head():
    """The honest limit of hash chaining."""
    original, rewritten = filled(), Ledger()
    for i in range(3):
        rewritten.append({"n": i + 10}, "2026-12-01")
    assert rewritten.verify()[0]
    assert not rewritten.verify(original.head)[0]


def test_every_record_cited_by_a_finding_exists(company):
    _, _, found = company
    known = source_records(found.world).keys()
    f = investigate(found, "agent:ledger-sweeper")
    cited = [x for i in f["observed"]["issues"] for x in i["evidence"]]
    cited += [x for r in f["observed"]["relationships"] + f["inferred"]["relationships"] for x in r["evidence"]]
    cited += [x for r in f["observed"]["lineage"] for x in r["evidence"]]
    assert cited and set(cited) <= known
