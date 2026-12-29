"""PART 4: every rule on a tiny company worked out by hand, on both sides of its limit."""

from dataclasses import replace

import pytest

from audit.worlds import ADMIN, READ, WRITE, approve, company, day, grant, mint, passes, use
from trusttrace.config import Config
from trusttrace.domain import AgentInstance, Credential, Dependency, Node, Perm
from trusttrace.engine.attenuation import check_delegations
from trusttrace.engine.authority import approvals_for, effective_authority, trace_lineage
from trusttrace.engine.capability import capabilities
from trusttrace.engine.detections import RULES, detect
from trusttrace.engine.discovery import discover
from trusttrace.engine.graph import graph_at
from trusttrace.engine.records import story


def found(w, rule):
    return [d for d in detect(discover(w)) if d.rule == rule]


def verdicts(w):
    w = discover(w).world
    return {c.delegation.id: (c.verdict, c.attenuates) for c in check_delegations(w, effective_authority(w))}


def test_attenuation_in_all_its_forms():
    parent = [grant("agent:a", READ), grant("agent:a", WRITE)]
    ok = [approve("agent:b", READ, WRITE)]
    assert verdicts(company(parent, [passes("d", "agent:a", "agent:b", READ)], ok)) == {"d": ("within limits", True)}
    assert verdicts(company(parent, [passes("d", "agent:a", "agent:b")], ok)) == {"d": ("within limits", False)}
    assert verdicts(company(parent, [passes("d", "agent:a", "agent:b", READ)])) == {"d": ("excessive", True)}
    assert verdicts(company(parent, [passes("d", "agent:a", "agent:b", ADMIN)], ok)) == {"d": ("expands authority", False)}
    assert verdicts(company(parent, [passes("d", "agent:a", "agent:b", READ, end=10)])) == {}


def test_deep_delegation_begins_after_the_limit():
    chain = [passes(f"d{i}", f"agent:{a}", f"agent:{b}") for i, (a, b) in enumerate(zip("abcde", "bcdef", strict=True))]
    assert Config().max_delegation_depth == 3
    assert not found(company([grant("agent:a")], chain[:3]), "deep-delegation")
    assert [d.subject for d in found(company([grant("agent:a")], chain[:4]), "deep-delegation")] == ["agent:e"]


@pytest.mark.parametrize(("days", "expected"), [((0, 10, 21), 1), ((0, 10, 20), 0), ((0, 25), 0), ((0, 0, 25), 0)])
def test_accumulation_needs_three_days_over_three_weeks(days, expected):
    perms = [READ, WRITE, ADMIN]
    w = company([grant("agent:a", p, start=d) for p, d in zip(perms, days, strict=False)])
    assert len(found(w, "permission-accumulation")) == expected
    assert len(found(w, "unapproved-permission")) == 1


def test_a_credential_of_somebody_else_is_noticed_and_ones_own_is_not():
    creds = (Credential("k-a", "agent:a", day(0)), Credential("k-b", "agent:b", day(0)))
    w = company([grant("agent:a")], credentials=creds,
                events=[use("agent:a", credential="k-a"), use("agent:a", credential="k-b"), use("agent:a", credential="k?")])
    d, = found(w, "credential-misuse")
    assert (d.subject, d.affected) == ("agent:a", ("agent:a", "agent:b", "app:x")) and d.evidence[0] == "k-b"
    assert len(d.evidence) == 2


@pytest.mark.parametrize(("instance", "at", "problem"), [
    ("run-1", 6, None), ("run-1", 5, None), ("run-1", 4, "outside the time"), ("run-1", 10, "outside the time"),
    ("run-2", 6, "belongs to agent:b"), ("run-3", 6, "does not know")])
def test_running_copies_are_compared_with_the_inventory(instance, at, problem):
    copies = (AgentInstance("run-1", "agent:a", day(5), day(10)), AgentInstance("run-2", "agent:b", day(0)))
    ds = found(company([grant("agent:a")], instances=copies, events=[use("agent:a", at=at, instance=instance)]),
               "runtime-mismatch")
    assert [problem in d.detail for d in ds] == ([True] if problem else [])


def test_only_successful_use_without_a_grant_is_an_unexpected_connection():
    w = company([grant("agent:a")], events=[use("agent:a", READ), use("agent:a", WRITE, success=False),
                                            use("agent:b", WRITE), use("agent:b", WRITE), use("agent:b", ADMIN, success=False)])
    d, = found(w, "unexpected-connection")
    assert d.subject == "agent:b" and len(d.evidence) == 2 and "app:x#write 2 times" in d.detail


def test_unknown_applications_owners_and_self_approval():
    w = company([grant("agent:a")], approvals=[approve("agent:a", READ, by="agent:a")],
                events=[use("agent:a", Perm("app:new", "read"))])
    nodes = {**w.nodes, "human:gone": Node("human:gone", "human", "gone", day(0), status="disabled"),
             "agent:b": replace(w.nodes["agent:b"], owner="human:gone"),
             "agent:c": replace(w.nodes["agent:c"], owner="agent:a")}
    w = replace(w, nodes=nodes)
    assert [d.subject for d in found(w, "unregistered-application")] == ["app:new"]
    assert {d.subject for d in found(w, "unclear-owner")} == {"agent:b", "agent:c"}
    assert [d.subject for d in found(w, "self-approval")] == ["agent:a"]
    assert [d.subject for d in found(w, "unapproved-permission")] == ["agent:a"]


def test_an_undeclared_delegation_is_dated_by_its_token():
    d, = found(company([grant("agent:a")], events=[mint("agent:a", "agent:b", READ, at=12)]), "undeclared-delegation")
    assert (d.subject, d.first_seen, d.last_seen) == ("agent:b", day(12), day(12))


def test_a_clean_company_has_no_problem_at_all():
    w = company([grant("agent:a")], [passes("d", "agent:a", "agent:b", READ)],
                [approve("agent:a", READ), approve("agent:b", READ)], [use("agent:a"), use("agent:b")])
    assert detect(discover(w)) == []


def test_every_rule_has_a_title_and_a_severity():
    assert RULES.keys() == Config().detection_severity.keys()


def test_capabilities_follow_dependencies_upwards_only():
    w = company(dependencies=(Dependency("service:pay", "app:mid", day(0)), Dependency("app:mid", "app:x", day(0)),
                              Dependency("service:other", "app:y", day(0)), Dependency("service:later", "app:x", day(40)),
                              Dependency("app:x", "app:mid", day(0))))
    extra = {i: Node(i, t, i, day(0), criticality=c) for i, t, c in (
        ("service:pay", "business_service", 5), ("service:other", "business_service", 5),
        ("service:later", "business_service", 5), ("app:mid", "application", 2), ("app:y", "application", 2))}
    w = replace(w, nodes={**w.nodes, **extra})
    assert [n.id for n in capabilities(w, "app:x")] == ["service:pay"] and capabilities(w, "agent:a") == []


def test_lineage_details_by_hand():
    w = discover(company([grant("agent:a", id="g1")], [passes("d", "agent:a", "agent:b", READ)], [approve("agent:a", READ)],
                         [use("agent:b", at=3), use("agent:b", at=4), use("agent:b", at=5, success=False)])).world
    line = trace_lineage(w, "agent:b", READ)
    assert line.chain == ("human:h", "agent:a", "agent:b") and line.delegated_by == "agent:a"
    assert (line.approval_lost_at, line.times_used, line.other_sources) == ("agent:b", 2, ())
    assert line.evidence == ("g1", "d", "ev-1", "ev-2")
    two = discover(company([grant("agent:a", id="g1"), grant("agent:b", id="g2")], [passes("d", "agent:a", "agent:b")])).world
    assert trace_lineage(two, "agent:b", READ).held.grant == "g2"
    assert trace_lineage(two, "agent:b", READ).other_sources == ("d",)
    assert trace_lineage(two, "agent:c", READ) is None


def test_last_seen_of_a_connection_is_its_latest_use_before_that_day():
    f = discover(company([grant("agent:a")], events=[use("agent:a", at=3), use("agent:a", at=9), use("agent:a", at=20)]))
    seen = {e.key: e.last_seen for e in graph_at(f, day(10)).edges}
    assert seen[("agent:a", "app:x", "has_access")] == day(9)


def test_the_story_is_told_in_order_and_names_refusals():
    w = company([grant("agent:a", id="g", start=2, end=8)], [passes("d", "agent:a", "agent:b", READ, start=1)],
                [approve("agent:a", READ)], [use("agent:a", at=5, success=False)])
    moments = story(w, ["ev-1", "g", "d", w.approvals[0].id])
    assert [m.record for m in moments] == [w.approvals[0].id, "d", "g", "ev-1"]
    assert "(refused)" in moments[-1].text and "ended 2026-01-09" in moments[2].text


# --- Added because mutation testing changed these lines and no test noticed ---

def test_an_approval_ends_at_its_exact_end():
    w = company(approvals=[replace(approve("agent:a", READ), expires_at=day(10))])
    assert [approvals_for(w, "agent:a", READ, at) is not None for at in (day(-1), day(0), day(9.9), day(10))] == [
        False, True, True, False]


def test_attenuation_lists_exactly_what_was_received_and_kept_back():
    w = discover(company([grant("agent:a", READ), grant("agent:a", WRITE)],
                         [passes("d", "agent:a", "agent:b", READ, ADMIN)])).world
    c, = check_delegations(w, effective_authority(w))
    assert (c.received, c.beyond_parent, c.unapproved, c.withheld) == ({READ, ADMIN}, {ADMIN}, {READ}, {WRITE})


def test_an_unregistered_application_is_shown_with_its_own_calls_only():
    new = Perm("app:new", "read")
    w = company([grant("agent:a")], events=[use("agent:a", at=1), use("agent:a", new, at=2), use("agent:b", new, at=8)])
    d, = found(w, "unregistered-application")
    assert d.evidence == ("ev-2", "ev-3") and d.affected == ("app:new", "agent:a", "agent:b")
    assert (d.first_seen, d.last_seen) == (day(2), day(8))
    node = discover(w).world.nodes["app:new"]
    assert (node.criticality, node.type, node.registered) == (3, "application", False)


def test_unknown_identities_are_not_given_an_importance():
    w = discover(company(events=[use("agent:zz", at=3), use("job", at=4)])).world
    assert [(w.nodes[i].criticality, w.nodes[i].type) for i in ("agent:zz", "job")] == [(1, "ai_agent"), (1, "unknown")]


@pytest.mark.parametrize(("monitored", "confidence"), [(1.0, 0.95), (0.4, 0.4)])
def test_confidence_in_dormancy_is_never_higher_than_what_is_monitored(monitored, confidence):
    w = company(credentials=(Credential("k", "agent:a", day(-300)),), events=[use("agent:b", at=1), use("agent:b", at=29)])
    w = replace(w, nodes={**w.nodes, "agent:a": replace(w.nodes["agent:a"], monitored=monitored)})
    d, = (d for d in detect(discover(w), Config(dormant_days=20)) if d.rule == "dormant-credential")
    assert d.confidence == confidence


def test_refused_calls_and_tokens_are_no_successful_connection():
    f = discover(company([grant("agent:a")], events=[use("agent:a", at=1, success=False), mint("agent:a", "agent:b", READ)]))
    assert not [r for r in f.relationships if r.kind == "accesses"]


def test_items_and_links_exist_from_their_very_first_moment():
    w = company([grant("agent:a", start=5)], [passes("d", "agent:a", "agent:b", start=7)],
                credentials=(Credential("k", "agent:a", day(6), stored_in="app:x"), Credential("k2", "agent:b", day(1))))
    f = discover(replace(w, nodes={**w.nodes, "agent:c": replace(w.nodes["agent:c"], created_at=day(4))}))

    def kinds(at):
        return {e.kind for e in graph_at(f, at).edges} - {"owns"}
    assert [kinds(day(n)) for n in (4.9, 5, 6, 7)] == [
        set(), {"has_access"}, {"has_access", "holds_secret_of"}, {"has_access", "holds_secret_of", "delegates_to"}]
    assert ["agent:c" in {n.id for n in graph_at(f, at).nodes} for at in (day(3.9), day(4))] == [False, True]


def followers(times: int, others: int = 0, lag: float = 2):
    """agent:b acts shortly after agent:a, again and again, and now and then without it."""
    second = 1 / 86400
    log = [e for n in range(times) for e in (use("agent:a", at=n + 1), use("agent:b", at=n + 1 + lag * second))]
    return company(events=log + [use("agent:b", at=n + 0.5) for n in range(others)])


def test_timing_links_begin_at_the_smallest_number_and_say_how_sure_they_are():
    least = Config().timing_min_count
    links = [r for r in discover(followers(least)).hidden if r.status == "inferred"]
    assert [(r.source, r.target, r.confidence, len(r.evidence)) for r in links] == [("agent:a", "agent:b", 0.75, 2 * least)]
    assert links[0].first_seen == day(1)
    assert not discover(followers(least - 1)).hidden
    assert not discover(followers(least, lag=Config().timing_window_seconds + 1)).hidden
    half = [r for r in discover(followers(least, others=least)).hidden if r.status == "inferred"]
    assert [r.confidence for r in half] == [0.55]  # 0.3 + 0.5 * one half


def test_a_known_link_is_not_guessed_a_second_time():
    w = followers(Config().timing_min_count)
    for d in (passes("d", "agent:a", "agent:b"), passes("d", "agent:b", "agent:a")):
        assert not [r for r in discover(replace(w, delegations=(d,))).hidden if r.status == "inferred"]


def test_shared_traces_need_the_smallest_number_of_repeats():
    least = Config().trace_min_count

    def log(n):
        pair = (("agent:a", 0), ("agent:b", 0.3))
        return [use(who, at=i + shift, trace=f"t{i}") for i in range(1, n + 1) for who, shift in pair]
    link, = discover(company(events=log(least))).hidden
    assert (link.source, link.target, link.confidence) == ("agent:a", "agent:b", round(least / (least + 1), 2))
    assert not discover(company(events=log(least - 1))).hidden


def test_the_story_says_what_a_record_does_not_prove():
    w = discover(company([grant("agent:a", id="g")], [passes("d0", "agent:a", "agent:b"), replace(
        passes("d1", "agent:a", "agent:c", READ), scope=frozenset())], events=[use("agent:d", WRITE)])).world
    seen = next(g.id for g in w.grants if g.basis == "observed")
    text = {m.record: m.text for m in story(w, ["g", "d0", "d1", seen])}
    assert "not on record" in text[seen] and "not on record" not in text["g"]
    assert "everything it has" in text["d0"] and "passed nothing on" in text["d1"]


def test_only_what_was_really_reached_counts_as_affected():
    log = [use("agent:zz", at=3), use("agent:zz", Perm("app:closed", "read"), at=4, success=False)]
    d, = found(company(events=log), "unregistered-identity")
    assert d.affected == ("agent:zz", "app:x")


def test_a_guessed_link_exists_from_its_first_clue():
    f = discover(followers(Config().timing_min_count))
    assert [any(e.kind == "possible_link" for e in graph_at(f, day(n)).edges) for n in (0.99, 1)] == [False, True]
