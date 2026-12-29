from dataclasses import replace

import pytest

from trusttrace.domain import Change, Node
from trusttrace.engine.change import ChangeError, ChangeLab
from trusttrace.engine.together import assess_together, merge
from trusttrace.synth.projects import ONLY_TOGETHER

PAIR = ["prj-message-cleanup", "prj-pay-messages"]


@pytest.fixture(scope="module")
def lab(company):
    return ChangeLab(company[2].world)


def chosen(company, ids):
    return [p for p in company[0].projects if p.id in ids]


def test_two_harmless_projects_open_a_route_together(company, lab):
    needed, who, target = ONLY_TOGETHER
    t = assess_together(lab, chosen(company, needed))
    assert {a.verdict for a in t.alone} == {"ready"} and t.joint.verdict == "not ready"
    [found] = t.interactions
    assert (found.kind, found.subject, found.detail) == ("new-reach", who, target) and set(found.projects) == needed
    assert found.route == (who, "app:notify-gateway", "svc:pay-messages", target)


def test_other_projects_are_not_blamed(company, lab):
    t = assess_together(lab, company[0].projects)
    assert [set(i.projects) for i in t.interactions] == [ONLY_TOGETHER[0]]
    apart = assess_together(lab, chosen(company, {"prj-parcel-tracking", "prj-pipeline-cleanup"}))
    assert apart.interactions == () and apart.joint.verdict == "ready"


def test_work_that_one_project_plans_and_another_makes_impossible(company, lab):
    world = company[2].world
    settlement = chosen(company, {"prj-cloud-settlement"})[0]
    keeps = next(g for g in world.grants if g.id in settlement.change.removes)
    needs = replace(settlement, id="prj-x", change=Change(workflows=(replace(
        settlement.change.workflows[0], id="plan-x", name="New check",
        steps=(replace(settlement.change.workflows[0].steps[0], principal=keeps.principal, perm=keeps.perm),)),)))
    t = assess_together(lab, [settlement, needs])
    found = [(i.kind, i.detail, i.projects) for i in t.interactions]
    assert ("impossible", "New check", ("prj-cloud-settlement", "prj-x")) in found


def test_contradicting_or_repeated_projects_are_refused(company, lab):
    p = company[0].projects[0]
    with pytest.raises(ChangeError, match="at least two"):
        assess_together(lab, [p])
    with pytest.raises(ChangeError, match="at least two"):
        assess_together(lab, [p, p])
    now = company[0].now
    one, two = (replace(p, id=f"p{i}", change=Change(nodes=(Node("app:new", "application", "new", now, criticality=i),)))
                for i in (1, 2))
    with pytest.raises(ChangeError, match="app:new is described differently"):
        merge([one, two])
    assert len(merge([one, replace(one, id="p3")]).nodes) == 1


def test_the_api_answers_and_stores_nothing(running):
    before = running.viewer.get("/projects").json()
    answer = running.analyst.post("/simulations/projects-together", json={"projects": PAIR}).json()
    assert answer["verdict"] == "not ready" and [p["verdict"] for p in answer["projects"]] == ["ready", "ready"]
    assert answer["only_together"][0]["needs"] == PAIR and "Simulation" in answer["warning"]
    assert running.viewer.get("/projects").json() == before
    ask = running.analyst.post
    assert ask("/simulations/projects-together", json={"projects": ["prj-nothing", PAIR[0]]}).status_code == 404
    assert ask("/simulations/projects-together", json={"projects": [PAIR[0]] * 2}).status_code == 422
    assert ask("/simulations/projects-together", json={"projects": PAIR[:1]}).status_code == 422
    assert running.viewer.post("/simulations/projects-together", json={"projects": PAIR}).status_code == 403
