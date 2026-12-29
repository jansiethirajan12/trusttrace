import json

import anthropic
import httpx
import httpx2
import pytest

from trusttrace.assistant.models import CLAUDE_DEFAULT, Claude, ModelProblem, Ollama, model_from
from trusttrace.settings import Settings, SettingsError, load_settings

SCHEMA = {"type": "object"}
GOOD = {"TRUSTTRACE_DATABASE_URL": "sqlite://", "TRUSTTRACE_JWT_SECRET": "x" * 32}


def ollama(answer, status=200, seen=None):
    def reply(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(status, json=answer)
    return Ollama("small", "http://127.0.0.1:11434", httpx.MockTransport(reply))


def claude(answer, status=200, seen=None, name=CLAUDE_DEFAULT):
    """The real Anthropic package, with only the network replaced."""
    def reply(request):
        if seen is not None:
            seen.append((request.headers, json.loads(request.content)))
        return httpx2.Response(status, json=answer)
    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(reply))
    return Claude(name, anthropic.Anthropic(api_key="test-key", http_client=http, max_retries=0))


def message(stop="end_turn", content=({"type": "text", "text": "{}"},)):
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": CLAUDE_DEFAULT, "content": list(content),
            "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}


def test_ollama_is_asked_for_the_agreed_form():
    seen = []
    assert ollama({"message": {"content": "{}"}, "done_reason": "stop"}, seen=seen).ask("rules", "facts", SCHEMA) == "{}"
    assert seen[0]["format"] == SCHEMA and seen[0]["options"]["num_ctx"] > 8000
    assert [m["role"] for m in seen[0]["messages"]] == ["system", "user"]


@pytest.mark.parametrize(("model", "why"), [
    (ollama({"error": "x"}, 404), "no model called small"), (ollama({}, 500), "error 500"),
    (ollama({"odd": 1}), "cannot be read"), (ollama({"message": {"content": "{"}, "done_reason": "length"}), "did not finish"),
    (ollama(httpx.ConnectError("no")), "Is it running"), (ollama(httpx.ReadTimeout("slow")), "too long"),
    (claude({"type": "error", "error": {"type": "authentication_error", "message": "bad"}}, 401), "refused the API key"),
    (claude({"type": "error", "error": {"type": "rate_limit_error", "message": "slow"}}, 429), "too many requests"),
    (claude({"type": "error", "error": {"type": "api_error", "message": "oops"}}, 500), "error 500"),
    (claude(message("refusal", ())), "declined"), (claude(message("max_tokens")), "max_tokens"),
    (claude(message(content=())), "empty answer")])
def test_every_failure_becomes_one_readable_problem(model, why):
    with pytest.raises(ModelProblem, match=why):
        model.ask("rules", "facts", SCHEMA)


def test_too_many_facts_are_refused_and_not_silently_cut():
    with pytest.raises(ModelProblem, match="too many facts"):
        ollama({}).ask("rules", "x" * 60_000, SCHEMA)


def test_claude_gets_facts_and_rules_apart_and_reads_the_last_text():
    seen = []
    content = ({"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": '{"a": 1}'})
    assert claude(message(content=content), seen=seen).ask("rules", "facts", SCHEMA) == '{"a": 1}'
    headers, body = seen[0]
    assert body["system"] == "rules" and body["messages"] == [{"role": "user", "content": "facts"}]
    assert body["output_config"]["format"]["schema"] == SCHEMA and body["fallbacks"] == "default"
    assert "server-side-fallback" in headers["anthropic-beta"]


def test_the_assistant_uses_no_model_unless_told_to():
    assert model_from(load_settings(GOOD)) is None
    local = model_from(load_settings({**GOOD, "TRUSTTRACE_ASSISTANT": "ollama", "TRUSTTRACE_ASSISTANT_MODEL": "gemma3:4b"}))
    assert (local.name, local.external) == ("gemma3:4b", False)
    remote = model_from(Settings("sqlite://", "x" * 32, assistant="claude"))
    assert (remote.name, remote.external) == (CLAUDE_DEFAULT, True)


@pytest.mark.parametrize("wrong", [
    {"TRUSTTRACE_ASSISTANT": "oracle"}, {"TRUSTTRACE_ASSISTANT": "ollama"},
    {"TRUSTTRACE_ASSISTANT": "ollama", "TRUSTTRACE_ASSISTANT_MODEL": "m", "TRUSTTRACE_OLLAMA_URL": "http://example.com"}])
def test_a_wrong_setting_stops_the_start(wrong):
    with pytest.raises(SettingsError):
        load_settings({**GOOD, **wrong})
