"""Halden Bank: the planted gaps, the open questions, and what follows from what."""

from dataclasses import replace
from datetime import date, timedelta

import networkx as nx
import pytest
import sqlalchemy as sa
from sqlalchemy.pool import StaticPool

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance.bank import ID, seed_bank
from trusttrace.governance.model import KINDS, Link, Record
from trusttrace.governance.questions import RULES, control_standing, open_questions
from trusttrace.governance.trace import trace

# What was planted: rule -> records
PLANTED = {
    "no-owner": {"app:customer-assist", "app:report-archive", "svc:report-export"},
    "risk-without-control": {"risk:cloud-concentration"},
    "control-not-shown": {"control:privileged-access-review", "control:conversation-sampling", "control:supplier-assurance"},
    "control-without-purpose": {"control:statement-proofreading"},
    "application-not-covered": {"app:customer-profile"},
    "application-without-service": {"app:report-archive"},
    "exception-expired": {"exception:shared-admin-account"},
    "issue-overdue": {"issue:incomplete-access-review"},
    "third-party-unused": {"vendor:paperlane"},
    "guess-not-confirmed": {"svc:report-export"},
}


@pytest.fixture(scope="module")
def bank():
    engine = sa.create_engine("sqlite://", poolclass=StaticPool)
    migrate(engine)
    with engine.begin() as conn:
        seed_bank(conn)
        return store.load(conn, ID)


def asked(r) -> dict[str, set[str]]:
    out = {}
    for q in open_questions(r):
        out.setdefault(q.rule, set()).add(q.record)
    return out


def with_record(r, id, **changed):
    old = r.records[id]
    values = {**old.values, **{k: v for k, v in changed.items() if k != "status"}}
    return replace(r, records={**r.records, id: replace(old, status=changed.get("status", old.status), values=values)})


def without(r, relation, source=None, target=None):
    return replace(
        r,
        links=tuple(
            x for x in r.links if not (x.relation == relation and source in (None, x.source) and target in (None, x.target))
        ),
    )


def on(r, day):
    return replace(r, organisation=replace(r.organisation, frozen_on=day))


def test_exactly_the_planted_gaps_are_found(bank):
    assert asked(bank) == PLANTED


@pytest.mark.parametrize(
    ("rule", "damage"),
    [
        ("risk-without-target", lambda r: without(r, "affects", "risk:dormant-accounts")),
        ("account-without-application", lambda r: without(r, "uses", "svc:report-export")),
        ("exception-not-backed", lambda r: without(r, "compensated-by", "exception:agent-without-limits")),
        ("issue-unconnected", lambda r: without(r, "concerns", "issue:agent-test-rights")),
        ("project-without-scope", lambda r: without(r, "changes", "project:archive-retirement")),
    ],
    ids=lambda x: x if isinstance(x, str) else "",
)
def test_the_other_rules_work_too(bank, rule, damage):
    assert rule not in PLANTED and rule in asked(damage(bank))


def test_every_rule_is_tested():
    assert len(RULES) == len(PLANTED) + 5


def test_missing_evidence_is_never_called_a_failure(bank):
    texts = " ".join(f"{q.what} {q.why} {q.next}" for q in open_questions(bank)).lower()
    assert "ineffective" not in texts and "has failed" not in texts
    for q in open_questions(bank):
        if q.rule == "control-not-shown":
            assert q.nature == "missing" and "neither working nor failed" in q.why


@pytest.mark.parametrize(
    ("status", "standing", "todo"),
    [
        ("requested", "evidence not settled", "provide the evidence"),
        ("submitted", "evidence not settled", "somebody else review"),
        ("under-review", "evidence not settled", "finish the review"),
        ("incomplete", "evidence not settled", "missing part"),
        ("rejected", "evidence not settled", "answers the objection"),
        ("accepted", "evidence accepted", None),
    ],
)
def test_each_state_of_evidence_has_its_own_next_step(bank, status, standing, todo):
    r = with_record(bank, "evidence:access-review-q3", status=status)
    control = r.records["control:privileged-access-review"]
    assert control_standing(r, control)[0] == standing
    found = [q.next for q in open_questions(r) if q.record == control.id]
    assert (todo in found[0]) if todo else not found


def test_accepted_evidence_gets_too_old_by_itself(bank):
    evidence, last = "evidence:release-records-nov", date(2027, 2, 28)
    assert [on(bank, d).records[evidence].state(d) for d in (last, last + timedelta(days=1))] == ["accepted", "expired"]
    assert "control:four-eyes-release" in asked(on(bank, last + timedelta(days=1)))["control-not-shown"]


def test_an_exception_counts_on_its_last_day_and_not_after(bank):
    last, exception = date(2027, 1, 31), "exception:agent-without-limits"
    assert exception not in asked(on(bank, last))["exception-expired"]
    assert exception in asked(on(bank, last + timedelta(days=1)))["exception-expired"]


def test_the_expired_exception_names_exposure_person_and_compensation(bank):
    q = next(q for q in open_questions(bank) if q.rule == "exception-expired")
    assert "2026-11-15" in q.what and "Privileged access is misused" in q.what and "0 have accepted evidence" in q.what
    assert q.next.startswith("Henrik Solberg") and "control:privileged-access-review" in q.involved
    shown = with_record(bank, "evidence:access-review-q3", status="accepted")
    assert "1 has accepted evidence" in next(q.what for q in open_questions(shown) if q.rule == "exception-expired")
    solved = with_record(bank, "risk:privileged-misuse", status="closed")
    assert "No open risk" in next(q.what for q in open_questions(solved) if q.rule == "exception-expired")


def test_an_approval_without_a_person_is_a_contradiction(bank):
    r = with_record(bank, "exception:agent-without-limits", approved_by=None)
    assert [q.nature for q in open_questions(r) if q.rule == "exception-not-backed"] == ["contradiction"]


def test_finished_records_ask_nothing(bank):
    final = {
        "identity": "left",
        "application": "retired",
        "service": "retired",
        "third-party": "ended",
        "project": "closed",
        "risk": "closed",
        "control": "retired",
        "evidence": "rejected",
        "issue": "closed",
        "exception": "closed",
    }
    r = replace(bank, links=(), records={k: replace(x, status=final[x.kind]) for k, x in bank.records.items()})
    assert open_questions(r) == []


# --- what follows from what ---


def test_the_agent_reaches_customer_payments_through_the_hub(bank):
    found = {x.id: x for x in trace(bank, "agent:customer-assist")}
    assert {"service:customer-payments", "service:customer-support", "service:daily-settlement"} <= set(found)
    assert [s.link.relation for s in found["service:customer-payments"].steps] == ["uses", "supports"]


def test_trouble_at_a_supplier_reaches_services_but_not_the_other_way_round(bank):
    assert "service:customer-payments" in {x.id for x in trace(bank, "vendor:ostra-cloud")}
    assert not trace(bank, "service:customer-payments")  # nothing depends on a service
    rests_on = {x.id for x in trace(bank, "service:customer-payments", upstream=True)}
    assert {"vendor:ostra-cloud", "app:core-ledger", "svc:payments-hub", "agent:customer-assist"} <= rests_on


def test_missing_evidence_can_be_followed_to_the_exception_it_weakens(bank):
    assert {"control:privileged-access-review", "risk:privileged-misuse", "exception:shared-admin-account"} <= {
        x.id for x in trace(bank, "evidence:access-review-q3")
    }


@pytest.mark.parametrize("upstream", [False, True])
def test_the_trace_agrees_with_a_second_calculation(bank, upstream):
    """NetworkX finds the same records at the same distance, for every record as a starting point."""
    both, sure = nx.DiGraph(), nx.DiGraph()
    carrying = [x for x in bank.links if x.relation != "reports-to"]  # who manages whom passes no trouble on
    for g, links in ((both, carrying), (sure, [x for x in carrying if x.basis != "inferred"])):
        g.add_nodes_from(bank.records)
        g.add_edges_from((x.source, x.target) if bank.relation(x).forward else (x.target, x.source) for x in links)
    for start in bank.records:
        known = nx.single_source_shortest_path_length(sure.reverse() if upstream else sure, start)
        possible = nx.single_source_shortest_path_length(both.reverse() if upstream else both, start)
        found = {x.id: x for x in trace(bank, start, upstream)}
        assert set(found) == set(possible) - {start}
        for id, x in found.items():
            assert x.certain == (id in known) and len(x.steps) == (known if x.certain else possible)[id]


def test_a_guess_is_used_only_if_nothing_better_exists(bank):
    guess = next(x for x in trace(bank, "svc:report-export") if x.id == "app:customer-profile")
    assert not guess.certain
    known = Link(999, "uses", "svc:report-export", "app:customer-assist", "declared", date(2026, 1, 1))
    back = Link(998, "needs", "app:customer-profile", "app:customer-assist", "declared", date(2026, 1, 1))
    r = replace(bank, links=(*bank.links, known, back))
    better = next(x for x in trace(r, "svc:report-export") if x.id == "app:customer-profile")
    assert better.certain and len(better.steps) == 2  # longer, but known


def test_circles_do_not_trap_the_trace(bank):
    circle = (Link(900, "needs", "app:core-ledger", "app:payments-hub", "declared", date(2026, 1, 1)),)
    found = [x.id for x in trace(replace(bank, links=bank.links + circle), "app:core-ledger")]
    assert len(found) == len(set(found)) and "app:core-ledger" not in found


def test_a_record_without_connections_reaches_nothing(bank):
    r = replace(bank, records={**bank.records, "app:lonely": Record("app:lonely", "application", "Lonely", "proposed")})
    assert trace(r, "app:lonely") == [] and len(KINDS) == 10
