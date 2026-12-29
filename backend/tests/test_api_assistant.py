import pytest
from test_assistant_answer import Scripted

from trusttrace.assistant.models import ModelProblem

AGENT = "agent:ledger-sweeper"


@pytest.fixture
def with_model(running):
    def use(model):
        running.app.state.model = model
        return running
    yield use
    running.app.state.model = None


def test_viewers_can_see_who_writes_but_not_ask(running):
    assert running.viewer.get("/assistant").json() == {"name": "built-in", "is_model": False, "leaves_computer": False}
    assert running.viewer.post("/assistant/answers", json={"task": "briefing"}).status_code == 403
    assert running.stranger.get("/assistant").status_code == 401


@pytest.mark.parametrize("body", [
    {"task": "briefing"}, {"task": "briefing", "identity": AGENT}, {"task": "explain", "identity": AGENT},
    {"task": "hypotheses", "identity": AGENT}, {"task": "next-evidence", "identity": AGENT},
    {"task": "compare", "since": "2026-08-01T00:00:00Z"}])
def test_every_task_works_without_a_model_and_leads_to_real_records(running, body):
    a = running.analyst.post("/assistant/answers", json=body).json()
    facts = {f["id"]: f for f in a["facts"]}
    assert a["writer"] == "built-in" and a["statements"]
    assert all(s["sources"] and set(s["sources"]) <= set(facts) for s in a["statements"])
    record = next(e for f in facts.values() for e in f["evidence"])
    assert running.viewer.get(f"/evidence/{record}").status_code == 200


@pytest.mark.parametrize(("body", "status"), [
    ({"task": "explain"}, 422), ({"task": "explain", "identity": "agent:nobody"}, 404), ({"task": "compare"}, 422),
    ({"task": "compare", "since": "2026-12-01T00:00:00Z"}, 422),
    ({"task": "compare", "since": "2026-08-01T00:00:00Z", "until": "2030-01-01T00:00:00Z"}, 422),
    ({"task": "question", "question": "Who?"}, 422), ({"task": "delete-everything"}, 422),
    ({"task": "briefing", "question": "x" * 501}, 422), ({"task": "briefing", "facts": []}, 422)])
def test_impossible_requests_are_refused(running, body, status):
    assert running.analyst.post("/assistant/answers", json=body).status_code == status


def test_a_question_goes_to_the_model_and_its_text_is_not_logged(with_model):
    api = with_model(Scripted(("The registry has no entry for agent:ledger-sweeper.", "fact", ["S1"])))
    a = api.analyst.post("/assistant/answers", json={"task": "question", "identity": AGENT, "question": "My secret question"})
    assert a.json()["writer"] == "scripted" and len(a.json()["statements"]) == 1
    logged = next(r for r in api.admin.get("/audit").json() if r["action"] == "assistant.asked")
    assert logged["target"] == AGENT and logged["detail"]["writer"] == "scripted" and "secret" not in str(logged)


def test_a_failing_model_is_reported_and_blocks_nobody(with_model):
    api = with_model(Scripted(fails=True))
    for _ in range(4):  # more than the number of places, so a place that is never given back would show
        r = api.analyst.post("/assistant/answers", json={"task": "question", "question": "Why?"})
        assert r.status_code == 503 and "asleep" in r.json()["detail"]
    assert api.analyst.post("/assistant/answers", json={"task": "briefing"}).json()["writer"] == "built-in"


def test_only_a_few_questions_run_at_once(with_model):
    class Nosy(Scripted):
        def ask(self, *_):  # asks again while two answers are already being written
            deeper.append(api.analyst.post("/assistant/answers", json={"task": "question", "question": "And?"}).status_code)
            raise ModelProblem("done")

    deeper = []
    api = with_model(Nosy())
    api.analyst.post("/assistant/answers", json={"task": "question", "question": "Why?"})
    assert 429 in deeper


def test_an_answer_never_reaches_the_ledger(with_model):
    api = with_model(Scripted(("The registry has no entry for agent:ledger-sweeper.", "fact", ["S1"])))
    before = api.viewer.get("/findings").json()
    api.analyst.post("/assistant/answers", json={"task": "explain", "identity": AGENT})
    assert api.viewer.get("/findings").json() == before
