from trusttrace.domain import Perm
from trusttrace.engine.authority import approvals_for, effective_authority
from trusttrace.engine.behaviour import compare_behaviour

AGENT = "agent:ledger-sweeper"


def test_every_row_agrees_with_the_logs_and_approvals(company):
    _, _, found = company
    w, authority = found.world, effective_authority(found.world)
    for id in ("wl:batch-runner-03", AGENT, "ci:build-08", "svc:legacy-billing"):
        rows = compare_behaviour(w, id, authority)
        assert {r.perm for r in rows} >= set(authority[id])
        for r in rows:
            used = [e for e in w.events if e.actor == id and e.type == "access" and e.success
                    and Perm(e.target, e.action) == r.perm]
            assert r.times_used == len(used)
            assert (r.verdict in ("as expected", "never used")) == (approvals_for(w, id, r.perm) is not None)
            assert (r.verdict in ("as expected", "not approved")) == bool(used)


def test_nothing_the_forgotten_agent_does_is_expected(company):
    _, _, found = company
    rows = compare_behaviour(found.world, AGENT, effective_authority(found.world))
    assert rows and {r.verdict for r in rows} <= {"not approved", "unapproved and unused"}


def test_api_behaviour_evidence_can_be_opened(running):
    rows = running.viewer.get(f"/identities/{AGENT}/behaviour").json()
    evidence = [x for r in rows for x in r["evidence"]]
    assert evidence and all(running.viewer.get(f"/evidence/{x}").status_code == 200 for x in evidence)
    assert running.viewer.get("/identities/agent:nobody/behaviour").status_code == 404


def test_a_suggested_fix_can_be_sent_straight_back(running):
    post = running.analyst.post
    options = post("/simulations/containment", json={"identity": AGENT}).json()["options"]
    for option in options[:3] + options[-3:]:
        again = post("/simulations/fixes", json={"identity": AGENT, "fixes": option["fixes"]})
        assert again.status_code == 200
        assert {k: again.json()[k] for k in option} == option
