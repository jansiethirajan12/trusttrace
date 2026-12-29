import random
from dataclasses import replace
from datetime import timedelta

import pytest

from trusttrace.config import Config
from trusttrace.domain import Change, Credential, Delegation, Grant, Node, Perm
from trusttrace.engine.attack import rehearse
from trusttrace.engine.change import ChangeError, ChangeLab, apply_change


@pytest.fixture(scope="module")
def changes(company):
    return ChangeLab(company[2].world)


def plan(company, key):
    return next(p.change for p in company[0].projects if p.id == f"prj-{key}")


def grant(world, who, resource, action, id="plan-1"):
    return Grant(id, who, Perm(resource, action), world.now)


def test_empty_change_changes_nothing(changes):
    i = changes.impact(Change())
    assert not (i.reach or i.links or i.control or i.unapproved or i.broken or i.touched or i.exposed)


def test_assessing_never_alters_the_company(company, changes):
    world = company[2].world
    before = replace(world)
    for p in world.projects:
        changes.impact(p.change)
    assert world == before


def _everyone(world, after):
    """The slow, obvious way: rehearse everybody in both worlds."""
    out = {}
    for n in after.nodes.values():
        if n.is_identity:
            old = rehearse(world, n.id).exposure if n.id in world.nodes else 0
            new = rehearse(after, n.id).exposure
            if old != new:
                out[n.id] = (old, new)
    return out


def test_shortcut_gives_the_same_answer_as_checking_everybody(company, changes):
    world, r = company[2].world, random.Random(5)
    people = [n.id for n in world.nodes.values() if n.is_identity]
    apps = [n.id for n in world.nodes.values() if n.type == "application"]
    trials = [p.change for p in world.projects]
    for _ in range(4):
        a, b = r.sample(people, 2)
        trials.append(Change(
            grants=(grant(world, r.choice(people), r.choice(apps), r.choice(["write", "deploy", "admin"])),),
            delegations=(Delegation("plan-d", a, b, "passthrough", world.now),),
            credentials=(Credential("plan-c", r.choice(people), world.now, stored_in=r.choice(apps)),),
            removes=frozenset(g.id for g in r.sample(world.grants, 5))))
    for change in trials:
        quick = {x.identity: (x.before, x.after) for x in changes.impact(change).reach if x.rise}
        assert quick == _everyone(world, apply_change(world, change))


def test_migration_connects_an_old_problem_to_the_new_system(company, changes):
    i = changes.impact(plan(company, "cloud-settlement"))
    old = next(r for r in i.reach if r.identity == "ci:build-08")
    assert not old.is_new and old.rise > 0
    assert set(old.new_targets) == {"data:settlement-replica", "service:daily-settlement"}
    assert old.relies_on == ("ci:build-08 holds app:secrets-hub#admin",)
    assert [w.name for w in i.broken] == ["Daily settlement check"]


def test_agent_inherits_more_than_the_plan_says(company, changes):
    i = changes.impact(plan(company, "refund-agent"))
    extra = {str(u.perm): u for u in i.unapproved}
    assert "app:payments-core#admin" in extra
    assert extra["app:payments-core#admin"].chain == ("agent:ops-orchestrator", "agent:refund-assistant")
    assert "app:claims-portal#read" not in extra  # this one was approved


def test_removing_a_permission_only_lowers_exposure(company, changes):
    i = changes.impact(plan(company, "pipeline-cleanup"))
    assert i.removed > 0 and i.added == 0 and not i.broken


def test_planned_dates_do_not_hide_the_effect(company, changes):
    """Everything planned starts in the future. Taken literally, no planned permission would be active yet."""
    world = company[2].world
    later = replace(grant(world, "ci:build-01", "app:payments-core", "admin"), granted_at=world.now + timedelta(days=90))
    assert changes.impact(Change(grants=(later,))).added > 0


def test_handing_out_what_the_parent_never_had_still_counts(company, changes):
    world, perm = company[2].world, Perm("app:payments-core", "admin")
    d = Delegation("plan-d", "agent:concierge", "agent:ticket-triage", "scoped", world.now, frozenset({perm}))
    assert ("agent:ticket-triage", perm) in {(u.identity, u.perm) for u in changes.impact(Change(delegations=(d,))).unapproved}


@pytest.mark.parametrize("bad, message", [
    (lambda w: Change(grants=(grant(w, "ci:typo", "app:wiki", "read"),)), "ci:typo"),
    (lambda w: Change(grants=(grant(w, "ci:build-01", "app:typo", "read"),)), "app:typo"),
    (lambda w: Change(grants=(grant(w, "ci:build-01", "app:wiki", "own"),)), "unknown action"),
    (lambda w: Change(grants=(grant(w, "ci:build-01", "app:wiki", "read", id=w.grants[0].id),)), "already exists"),
    (lambda w: Change(nodes=(w.nodes["app:wiki"],)), "already exists"),
    (lambda w: Change(nodes=(Node("data:new", "data_asset", "new", w.now),)), "needs a data class"),
    (lambda w: Change(nodes=(Node("svc:new", "service_account", "new", w.now, owner="human:nobody"),)), "human:nobody"),
    (lambda w: Change(removes=frozenset({"grant-typo"})), "cannot remove"),
    (lambda w: Change(delegations=(Delegation("d", "ci:build-01", "ci:build-01", "scoped", w.now),)), "itself"),
])
def test_a_plan_with_a_mistake_is_refused_instead_of_looking_harmless(company, changes, bad, message):
    with pytest.raises(ChangeError, match=message):
        changes.impact(bad(company[2].world))


def test_config_weights_are_used(company):
    world = company[2].world
    strict = ChangeLab(world, Config(data_weight={"internal": 1, "confidential": 6, "restricted": 10}))
    change = plan(company, "yard-planner")
    assert strict.impact(change).added == 2 * ChangeLab(world).impact(change).added
