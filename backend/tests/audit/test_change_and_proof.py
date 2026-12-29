"""Phase 3: planned changes, evidence packages, the assistant's checker and the Research Lab.

The numbers P3-... are those of docs/audits/phase-3/findings-register.md. Each of those tests failed before its fix.
"""

import copy
import random
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from audit.test_properties import SOME, worlds
from audit.worlds import ADMIN, NOW, READ, WRITE, approve, company, day, grant
from trusttrace.assistant.answer import TASKS, answer
from trusttrace.assistant.check import SENTENCE, Checker, Statement
from trusttrace.assistant.facts import Dossier, Fact, about_fixes, about_identity
from trusttrace.config import Config
from trusttrace.domain import Approval, Change, Credential, Delegation, Dependency, Grant, Node, Perm, Project
from trusttrace.engine.attack import rehearse
from trusttrace.engine.change import ChangeError, ChangeLab, apply_change
from trusttrace.engine.discovery import discover
from trusttrace.engine.findings import investigate
from trusttrace.engine.gates import assess
from trusttrace.engine.remediation import ContainmentLab
from trusttrace.engine.safer import find_safer
from trusttrace.engine.snapshots import compare_states
from trusttrace.engine.together import assess_together, merge
from trusttrace.ledger.chain import Ledger
from trusttrace.ledger.package import build_package, check_package, cited, digest

A, B = "agent:a", "agent:b"
LEDGER, CARDS = Perm("data:ledger", "read"), Perm("data:cards", "read")

FACTS = Dossier(A, (
    Fact("S1", "observed", "agent:a holds app:pay#admin without approval and used it 3 times."),
    Fact("S2", "simulated", "If agent:a were compromised, the attacker could reach data:cards over 4 routes."),
    Fact("S3", "calculated", "The trust drift of agent:a is 68.2 out of 100. The fix is not safe."),
    Fact("S4", "declared", "app:pay#read was approved for agent:a."),
    Fact("S5", "observed", "agent:a wrote 24 files.")))
CHECK = Checker(FACTS, [A, "app:pay", "data:cards"])


def problem(kind, text, *sources):
    return CHECK.problem(Statement(text, kind, sources))


# --- The assistant's checker ---

@pytest.mark.parametrize(("kind", "text", "source"), [
    ("next-step", "The agent was compromised. Disable it now.", "S2"),
    ("next-step", "This is a confirmed vulnerability, so shut everything down.", "S1"),
    ("next-step", "It is safe to delete agent:a.", "S1"),
    ("next-step", "Remove it, because agent:a was never approved.", "S4"),
    ("hypothesis", "The owner may have left. The agent was hacked by an insider.", "S1"),
    ("hypothesis", "It may be old, and agent:a was hacked.", "S1"),
    ("hypothesis", "agent:a may be fine. It is approved.", "S1"),
    ("fact", "agent:a was compromised. An attacker could reach data:cards.", "S2"),
    ("fact", "The attacker reached data:cards. It could matter.", "S2"),
    ("fact", "Attackers have read data:cards, which could matter.", "S2")])
def test_p3_001_no_kind_of_sentence_can_report_an_incident_that_never_happened(kind, text, source):
    assert problem(kind, text, source)


@pytest.mark.parametrize(("text", "source"), [
    ("agent:a used it thirty times.", "S1"), ("The number of uses is thirty", "S1"), ("agent:a used it a hundred times.", "S1"),
    ("agent:a wrote twenty-five files.", "S5"),
    ("Half of the company used agent:a.", "S1"), ("agent:a used it on Monday.", "S1"), ("agent:a used it last week.", "S1"),
    ("The fix is safe.", "S3"), ("No attacker could reach data:cards.", "S2")])
def test_p3_002_numbers_in_words_vague_dates_and_reversed_statements_are_noticed(text, source):
    assert problem("fact", text, source)


@pytest.mark.parametrize("text", ["agent:a was comp\u200bromised.", "\u0430gent:other also holds it.", "agent:a is s\u0430fe."])
def test_p3_003_hidden_and_look_alike_letters_are_noticed(text):
    assert "hidden or foreign" in problem("fact", text, "S1")


@pytest.mark.parametrize(("kind", "text", "source"), [
    ("fact", "agent:a wrote twenty-four files.", "S5"), ("fact", "agent:a used its admin permission three times.", "S1"),
    ("fact", "If agent:a were compromised, an attacker could reach data:cards.", "S2"),
    ("fact", "The fix is not safe.", "S3"), ("hypothesis", "An attacker may have used agent:a.", "S1"),
    ("hypothesis", "Somebody may have forgotten it. It used the permission 3 times.", "S1"),
    ("next-step", "Find out whether agent:a was compromised.", "S1"), ("next-step", "Ask who approved app:pay#admin.", "S1"),
    ("next-step", "agent:a was never approved, so ask its owner.", "S1"),
    ("next-step", "Check if it would be safe to remove agent:a.", "S1")])
def test_honest_sentences_still_pass(kind, text, source):
    assert problem(kind, text, source) is None


def test_the_built_in_writer_always_passes_its_own_check(company):
    """Otherwise the stricter check would silently shorten answers."""
    world, _, found = company
    names = [x for n in found.world.nodes.values() for x in (n.id, n.name)]
    people = random.Random(3).sample(sorted(n.id for n in found.world.nodes.values() if n.is_identity), 12)
    for who in {"agent:ledger-sweeper", "ci:web-release", *people}:
        about = about_identity(found.world, investigate(found, who), None, 30)
        fixes = about_fixes(who, ContainmentLab(found.world, who))
        for task in ("explain", "briefing", "hypotheses", "next-evidence", "trade-offs"):
            made = answer(task, fixes if task == "trade-offs" else about, names)
            assert not made.withheld and "There is more" not in made.note, (who, task)
            assert made.statements or task in ("hypotheses", "next-evidence")


@SOME
@given(st.lists(st.sampled_from([*(s for f in FACTS.facts for s in SENTENCE.split(f.text)), "It was hacked.", "It may be old.",
                                 "The attacker got in.", "Look at the logs.", "It is safe."]), min_size=1, max_size=4),
       st.sampled_from(["fact", "hypothesis", "next-step"]))
def test_an_invented_sentence_never_passes_in_any_company_of_others(sentences, kind):
    sources = tuple(f.id for f in FACTS.facts)
    if {"It was hacked.", "The attacker got in."} & set(sentences):
        assert CHECK.problem(Statement(" ".join(sentences), kind, sources))


def test_every_task_is_known_to_the_writer():
    assert set(TASKS) == {"explain", "briefing", "compare", "trade-offs", "hypotheses", "next-evidence", "question"}


# --- The evidence package ---

@pytest.fixture(scope="module")
def package(company):
    found = company[2]
    finding = investigate(found, "agent:ledger-sweeper")
    records = {i: {"id": i, "kind": "record", "text": f"content of {i}"} for i in cited(finding)}
    ledger = Ledger()
    entry = ledger.append({"finding": finding, "snapshot": "s", "recorded_by": "x",
                           "evidence_hashes": {i: digest(r) for i, r in records.items()}}, "2026-12-01T00:00:00+00:00")
    return build_package(entry, ledger, records.get, "x", datetime.now(UTC))


def test_p3_004_a_removed_record_cannot_be_excused_as_not_found(package):
    changed = copy.deepcopy(package)
    changed["records_not_found"].append(changed["source_records"].pop(0)["id"])
    ok, message = check_package(changed)
    assert not ok and "INCOMPLETE: 1" in message


def test_p3_005_a_record_that_nobody_cited_cannot_be_slipped_in(package):
    for extra in ({"id": "ev-99999", "kind": "event", "text": "invented"}, package["source_records"][0]):
        changed = copy.deepcopy(package)
        changed["source_records"].append(extra)
        ok, message = check_package(changed)
        assert not ok and "ALTERED" in message


def test_a_record_that_was_missing_from_the_start_is_still_accepted(company):
    finding = investigate(company[2], "agent:ledger-sweeper")
    ledger = Ledger()
    entry = ledger.append({"finding": finding, "snapshot": "s", "recorded_by": "x", "evidence_hashes": {}}, "2026-12-01")
    assert check_package(build_package(entry, ledger, {}.get, "x", datetime.now(UTC)))[0]


def test_any_change_to_the_protected_part_is_noticed(package):
    """Changes one value after the other, everywhere in the entry and in the enclosed records."""
    rng, seen = random.Random(1), 0
    assert check_package(package)[0]
    for _ in range(150):
        changed = copy.deepcopy(package)
        spot = changed[rng.choice(["entry", "source_records"])]
        while True:
            keys = list(spot) if isinstance(spot, dict) else range(len(spot))
            if not keys:
                break
            key = rng.choice(list(keys))
            if isinstance(spot[key], (dict, list)) and spot[key]:
                spot = spot[key]
                continue
            spot[key] = "changed"
            seen += 1
            assert not check_package(changed)[0], key
            break
    assert seen > 100


def test_a_hash_does_not_depend_on_the_order_of_the_fields():
    assert digest({"id": "1", "kind": "x"}) == digest({"kind": "x", "id": "1"}) != digest({"id": "2", "kind": "x"})


@pytest.mark.parametrize("bad", [None, [], "x", 5, {}, {"kind": "trusttrace-investigation-package"}])
def test_nonsense_is_refused_without_a_crash(bad, package):
    assert not check_package(bad)[0]
    for part in ("entry", "source_records", "records_not_found"):
        for value in (None, 5, [None], [["x"]]):
            assert not check_package({**package, part: value})[0]


def test_a_finding_says_what_it_would_mean_for_the_business(company):
    found = company[2]
    impact = investigate(found, "agent:ledger-sweeper")["simulated"]["business_impact"]
    assert {"id": "service:customer-payments", "criticality": 5} in impact["services_disrupted"]
    assert {"id": "data:payment-cards", "data_class": "restricted"} in impact["data_exposed"]
    r = rehearse(found.world, "agent:ledger-sweeper")
    named = {x["id"] for part in impact.values() for x in part}
    assert named == set(r.targets) | {id for id, _ in r.downstream}


# --- Two stored states ---

def test_p3_007_a_lost_approval_is_a_change_although_the_power_stayed():
    held = [grant(A, ADMIN)]
    before, after = company(held, approvals=[approve(A, ADMIN)]), company(held)
    [lost] = compare_states(discover(before), discover(after)).power
    assert not lost.gained and not lost.lost and [p.perm for p in lost.no_longer_approved] == [ADMIN]
    assert lost.unapproved_gain > 0
    [back] = compare_states(discover(after), discover(before)).power
    assert [p.perm for p in back.now_approved] == [ADMIN] and back.unapproved_gain == 0


@SOME
@given(worlds(), worlds())
def test_comparing_backwards_gives_the_opposite(w1, w2):
    a, b = discover(w1), discover(w2)
    there, back = compare_states(a, b), compare_states(b, a)
    assert there.new_nodes == back.gone_nodes and {e.key for e in there.new_edges} == {e.key for e in back.gone_edges}

    def perms(changes, name):
        return {(c.identity, p.perm) for c in changes for p in getattr(c, name)}
    for one, other in (("gained", "lost"), ("no_longer_approved", "now_approved")):
        assert perms(there.power, one) == perms(back.power, other) and perms(there.power, other) == perms(back.power, one)
    assert not any(vars(compare_states(a, a)).values())


# --- Planned changes ---

def with_data(world):
    more = [Node(f"data:{name}", "data_asset", name, day(0), data_class="restricted", owner="human:h")
            for name in ("ledger", "cards")]
    return replace(world, nodes={**world.nodes, **{n.id: n for n in more}})


def project(change, id="p", evidence=()):
    return Project(id, id, "permission-change", "human:h", "", NOW, change, frozenset(evidence))


def approved(who, perm, id):
    return {"grants": (Grant(f"g-{id}", who, perm, NOW),),
            "approvals": (Approval(f"a-{id}", who, "human:h", frozenset({perm}), NOW),)}


def test_p3_006_swapping_one_sensitive_target_for_another_does_not_pass():
    world = with_data(company([grant(A, LEDGER, id="old")]))
    a = assess(ChangeLab(world), project(Change(**approved(A, CARDS, "new"), removes=frozenset({"old"}))))
    gate = next(g for g in a.gates if g.id == "existing-reach")
    assert gate.status == "fail" and "data:cards" in gate.reasons[0]
    assert a.impact.added == a.impact.removed == Config().data_weight["restricted"]
    assert a.impact.reach[0].rise == 0


@st.composite
def plans(draw, prefix="n"):
    who = st.sampled_from([f"agent:{x}" for x in "abcde"])
    perm = st.sampled_from([READ, WRITE, ADMIN, LEDGER, CARDS])
    grants = tuple(Grant(f"{prefix}g{i}", draw(who), draw(perm), NOW) for i in range(draw(st.integers(0, 3))))
    delegations = []
    for i in range(draw(st.integers(0, 2))):
        a, b = draw(who), draw(who)
        assume(a != b)
        delegations.append(Delegation(f"{prefix}d{i}", a, b, "passthrough", NOW))
    credentials = tuple(Credential(f"{prefix}c{i}", draw(who), NOW, stored_in="app:x") for i in range(draw(st.integers(0, 1))))
    return Change(grants=grants, delegations=tuple(delegations), credentials=credentials)


def everybody(world, change):
    """The naive way: rehearse everybody, before and after."""
    after, out = apply_change(world, change), {}
    for n in after.nodes.values():
        if n.is_identity:
            old, new = rehearse(world, n.id).targets, rehearse(after, n.id).targets
            if old != new:
                out[n.id] = (old, new)
    return out


@SOME
@given(worlds(), plans(), st.integers(0, 5))
def test_the_reported_reach_equals_rehearsing_everybody(w, change, n):
    w = with_data(discover(w).world)
    change = replace(change, removes=frozenset(g.id for g in w.grants[n:n + 1]))
    i, truth = ChangeLab(w).impact(change), everybody(w, change)
    assert {r.identity: set(r.new_targets) for r in i.reach if r.gained or r.lost} == {
        who: set(new) - set(old) for who, (old, new) in truth.items()}
    assert i.added == round(sum(max(0, v - old.get(t, 0)) for old, new in truth.values() for t, v in new.items()), 2)
    assert i.removed == round(sum(max(0, v - new.get(t, 0)) for old, new in truth.values() for t, v in old.items()), 2)


@SOME
@given(worlds(), plans())
def test_adding_things_never_lowers_exposure_and_every_new_target_fails_a_gate(w, change):
    w = with_data(discover(w).world)
    a = assess(ChangeLab(w), project(change))
    assert a.impact.removed == 0
    opened = any(r.new_targets for r in a.impact.reach)
    assert opened <= ("existing-reach" in a.failed)  # nobody here is new


@SOME
@given(worlds(), plans())
def test_a_safer_version_is_never_worse_in_any_company(w, change):
    lab = ChangeLab(with_data(discover(w).world))
    before = assess(lab, project(change))
    if safer := find_safer(lab, before):
        old, new = before.impact, safer.assessment.impact
        assert new.added - new.removed <= old.added - old.removed
        assert sum(u.weight for u in new.unapproved) <= sum(u.weight for u in old.unapproved)


def judge(change, world=None, evidence=()):
    a = assess(ChangeLab(world or with_data(company())), project(change, evidence=evidence))
    return {g.id: g.status for g in a.gates}


SERVICE = Node("service:pay", "business_service", "pay", day(0), criticality=5, owner="human:h")


def test_a_gate_judges_only_what_concerns_it():
    """Found by breaking the code: nobody noticed when a gate judged plans that it has nothing to do with."""
    nothing = "not applicable"
    plain = judge(Change(**approved(A, READ, "x")))
    assert plain["approval"] == "pass"
    assert {plain[g] for g in ("ownership", "vendor", "powerful-access", "data-protection", "fallback")} == {nothing}
    strong = Change(**approved(A, ADMIN, "x"))
    assert judge(strong)["powerful-access"] not in ("pass", nothing)
    assert judge(strong, evidence=[("access-review", f"{A} {ADMIN}")])["powerful-access"] == "pass"
    store = Node("data:new", "data_asset", "new", NOW, data_class="restricted", owner="human:h")
    assert judge(Change(nodes=(store,)))["data-protection"] not in ("pass", nothing)
    assert judge(Change(nodes=(replace(store, data_class="internal"),)))["data-protection"] == nothing


@pytest.mark.parametrize(("source", "asked"), [
    (SERVICE, True), (replace(SERVICE, criticality=1), False),
    (Node("app:big", "application", "big", day(0), criticality=5), False)])
def test_only_critical_services_need_a_fallback(source, asked):
    world = with_data(company())
    world = replace(world, nodes={**world.nodes, source.id: source})
    assert (judge(Change(dependencies=(Dependency(source.id, "app:x", NOW),)), world)["fallback"] != "not applicable") == asked


def test_a_vendor_that_reaches_something_sensitive_fails_even_with_a_review():
    world = with_data(company())
    world = replace(world, nodes={**world.nodes, "vendor:v": Node("vendor:v", "vendor", "v", day(0)),
                                  A: replace(world.nodes[A], vendor="vendor:v")})
    assert judge(Change(**approved(A, LEDGER, "x")), world, [("vendor-review", "vendor:v")])["vendor"] == "fail"


def test_a_handover_that_was_approved_completely_is_left_alone():
    both = [grant(A, READ, id="1"), grant(A, LEDGER, id="2")]
    lab = ChangeLab(with_data(company(both, approvals=[approve(B, READ, LEDGER)])))
    fine = Change(delegations=(Delegation("d", A, B, "scoped", NOW, frozenset({READ, LEDGER})),))
    assert find_safer(lab, assess(lab, project(fine))) is None
    lab = ChangeLab(with_data(company(both, approvals=[approve(B, READ)])))
    safer = find_safer(lab, assess(lab, project(fine)))
    assert [t.label for t in safer.tweaks] == [f"Let {A} hand {B} only what was approved: {READ}"]
    assert safer.tweaks[0].exposure_saved == Config().data_weight["restricted"]


def test_only_data_has_a_data_class(company):
    with pytest.raises(ChangeError, match="unsuitable data class"):
        ChangeLab(company[2].world).impact(Change(nodes=(Node("app:new", "application", "new", NOW, data_class="internal"),)))


def test_a_new_identity_is_new_and_few_routes_are_not_called_a_minimum():
    new = Node("svc:new", "service_account", "new", NOW, owner="human:h", purpose="x")
    i = ChangeLab(with_data(company())).impact(Change(nodes=(new,), **approved("svc:new", CARDS, "x")))
    assert [(r.identity, r.is_new, r.before) for r in i.reach] == [("svc:new", True, 0)] and not i.paths_are_minimum


def test_losing_one_of_two_routes_is_reported_although_the_target_stays():
    w = with_data(company([grant(A, LEDGER, id="direct"), grant(A, ADMIN, id="admin"), grant(B, LEDGER, id="b")]))
    w = replace(w, nodes={**w.nodes, "app:x": replace(w.nodes["app:x"], runs_as=B)})
    [reach] = [r for r in ChangeLab(w).impact(Change(removes=frozenset({"admin"}))).reach if r.identity == A]
    assert reach.before == reach.after and not reach.new_targets and not reach.gained and not reach.lost


def test_the_report_of_a_plan_describes_it_correctly():
    lab = ChangeLab(with_data(company([grant(A, LEDGER)])))
    whole = Delegation("w", A, B, "passthrough", NOW)
    some = Delegation("s", A, "agent:c", "scoped", NOW, frozenset({LEDGER}))
    a = assess(lab, project(Change(nodes=(replace(SERVICE, id="service:new"),), delegations=(whole, some))))
    assert {(x.target, x.detail) for x in a.impact.links if x.kind == "delegates_to"} == {
        (B, "everything the parent holds"), ("agent:c", str(LEDGER))}
    assert a.impact.new_identities == ()  # a service is not an identity
    inherited = [e for e in a.evidence if e.kind == "approval"]
    assert inherited and {e.status for e in inherited} == {"missing"}
    safer = find_safer(lab, a)
    assert [t.unapproved_saved for t in safer.tweaks] == [u.weight for u in a.impact.unapproved]


# --- Several projects at once ---

@SOME
@given(worlds(), plans("x"), plans("y"), plans("z"))
def test_what_only_happens_together_agrees_with_a_naive_comparison(w, x, y, z):
    w = with_data(discover(w).world)
    chosen = [project(c, id) for c, id in ((x, "x"), (y, "y"), (z, "z"))]
    t = assess_together(ChangeLab(w), chosen)

    def news(*some):
        found = everybody(w, merge(some))
        return {(who, target) for who, (old, new) in found.items() for target in new if target not in old}
    alone = set().union(*(news(p) for p in chosen))
    got = {(i.subject, i.detail): set(i.projects) for i in t.interactions if i.kind == "new-reach"}
    assert got.keys() == news(*chosen) - alone
    for fact, needs in got.items():
        assert needs == {p.id for p in chosen if fact not in news(*(q for q in chosen if q is not p))}


def test_the_order_of_the_projects_changes_nothing(company):
    lab, projects = ChangeLab(company[2].world), list(company[0].projects)
    first = assess_together(lab, projects)
    random.Random(2).shuffle(projects)
    second = assess_together(lab, projects)
    assert first.joint.verdict == second.joint.verdict and first.joint.impact.added == second.joint.impact.added
    assert [(i.subject, i.detail, set(i.projects)) for i in first.interactions] == [
        (i.subject, i.detail, set(i.projects)) for i in second.interactions]
