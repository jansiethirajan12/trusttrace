"""The policy server. The comparison with a real OPA runs when TRUSTTRACE_TEST_OPA holds its address:

    docker run --rm -d -p 127.0.0.1:8181:8181 -v ../policies:/policies:ro openpolicyagent/opa:1.23.3-static \\
        run --server --addr 0.0.0.0:8181 --ignore "*_test.rego" /policies
"""

import os
from dataclasses import replace

import httpx
import pytest
from apitools import SECRET

from trusttrace.engine.assessment import report
from trusttrace.engine.change import ChangeLab
from trusttrace.engine.gates import Gate, assess, built_in_policy
from trusttrace.policy.opa import OpaPolicy, PolicyUnavailable, policy_from
from trusttrace.settings import Settings, SettingsError

OPA = os.environ.get("TRUSTTRACE_TEST_OPA", "")
GOOD = {"id": "own", "title": "Our own rule", "status": "pass", "reasons": []}


def answering(handler) -> OpaPolicy:
    return OpaPolicy("", httpx.Client(base_url="http://opa.test", transport=httpx.MockTransport(handler)))


def saying(**content) -> OpaPolicy:
    return answering(lambda _: httpx.Response(200, json=content))


def test_the_policy_decides_and_not_the_engine(company):
    """A security team can add a gate of its own, and the verdict follows it."""
    seen = []

    def strict(facts):
        seen.append(facts)
        return [Gate("size", "Nothing may add exposure", "fail" if facts["impact"]["added_exposure"] else "pass", ())]

    world = company[2].world
    for p in company[0].projects:
        a = assess(ChangeLab(world, policy=strict), p)
        assert a.verdict == ("not ready" if a.impact.added else "ready")
    assert "verdict" not in str(seen)


@pytest.mark.parametrize("content", [
    {}, {"result": []}, {"result": None}, {"result": [{**GOOD, "status": "fine"}]}, {"result": [{"id": "own"}]},
    {"result": [{**GOOD, "reasons": [1]}]}])
def test_an_unusable_answer_is_never_read_as_approval(content):
    with pytest.raises(PolicyUnavailable):
        saying(**content)({})


def test_no_answer_means_no_verdict():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    for policy in (answering(refuse), answering(lambda _: httpx.Response(500)),
                   answering(lambda _: httpx.Response(200, text="not JSON"))):
        with pytest.raises(PolicyUnavailable):
            policy({})


def test_the_name_changes_with_the_rules():
    one, two = (saying(result=[{"id": "gates.rego", "raw": text}]).name for text in ("package a", "package b"))
    assert one != two and one.startswith("OPA policy ")


def test_without_a_server_the_built_in_rules_are_named(company):
    assert policy_from("") is None
    assert report(ChangeLab(company[2].world), company[0].projects[0])["judged_by"] == "built-in rules"


def test_the_api_gives_no_verdict_while_the_server_is_down(running):
    store = running.app.state.analyses
    lab = store.latest().changes
    lab.policy = answering(lambda _: httpx.Response(500))
    try:
        assert running.viewer.get("/overview").status_code == 200  # everything else still works
        answer = running.viewer.get("/projects/prj-parcel-tracking/assessment")
        assert answer.status_code == 503 and "no verdict" in answer.json()["detail"]
    finally:
        lab.policy = None


def test_the_address_must_be_a_web_address():
    with pytest.raises(SettingsError, match="OPA"):
        Settings("sqlite://", SECRET, opa_url="file:///etc/passwd")


@pytest.mark.skipif(not OPA, reason="set TRUSTTRACE_TEST_OPA to test with a real policy server")
def test_the_policy_file_and_the_built_in_rules_agree(company):
    """Two versions of the same rules must not drift apart. Compares every project, with and without its documents."""
    server, world = policy_from(OPA), company[2].world
    seen = []

    def both(facts):
        mine, theirs = built_in_policy(facts), server(facts)
        assert mine == theirs
        seen.extend(g.status for g in mine)
        return mine

    lab = ChangeLab(world, policy=both)
    for p in company[0].projects:
        a = assess(lab, p)
        assess(lab, replace(p, evidence=frozenset()))
        assess(lab, replace(p, evidence=frozenset((e.kind, e.about) for e in a.evidence)))
        report(lab, p)
    assert set(seen) == {"pass", "fail", "evidence missing", "not applicable"}
    assert server.name.startswith("OPA policy ")
