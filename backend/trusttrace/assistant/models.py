"""Connections to AI models. Each one takes instructions and a question and returns text. Nothing else depends on the maker.

    Ollama   a model on this computer: free, and nothing leaves the machine
    Claude   a model from Anthropic over the internet: costs money, and the facts are sent there
"""

from __future__ import annotations

from typing import Protocol

import httpx

from ..settings import Settings, SettingsError

CLAUDE_DEFAULT = "claude-opus-5-6"
ANSWER_TOKENS = 2500


class ModelProblem(Exception):
    """The model gave no usable answer. The message is shown to the user, so it never contains a secret."""


class Model(Protocol):
    name: str
    external: bool  # do the facts leave this computer?

    def ask(self, system: str, prompt: str, schema: dict) -> str: ...


class Ollama:
    external = False
    CONTEXT = 12_288

    def __init__(self, name: str, url: str, transport: httpx.BaseTransport | None = None):
        self.name = name
        # trust_env=False: ignore any proxy, so a "local" question can never take a detour over the network
        self._http = httpx.Client(base_url=url, timeout=httpx.Timeout(170, connect=3), trust_env=False, transport=transport)

    def ask(self, system: str, prompt: str, schema: dict) -> str:
        # Ollama silently drops what does not fit. Three characters per token is a cautious estimate
        if (len(system) + len(prompt)) / 3 + ANSWER_TOKENS > self.CONTEXT:
            raise ModelProblem("there are too many facts for the local model")
        try:
            r = self._http.post("/api/chat", json={
                "model": self.name, "stream": False, "think": False, "format": schema,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "options": {"temperature": 0, "num_ctx": self.CONTEXT, "num_predict": ANSWER_TOKENS}})
        except httpx.TimeoutException:
            raise ModelProblem("the local model took too long") from None
        except httpx.HTTPError:
            raise ModelProblem("Ollama cannot be reached. Is it running?") from None
        if r.status_code == 404:
            raise ModelProblem(f"Ollama has no model called {self.name}")
        if r.status_code != 200:
            raise ModelProblem(f"Ollama answered with error {r.status_code}")
        try:
            answer = r.json()
            text = answer["message"]["content"]
        except (ValueError, KeyError, TypeError):
            raise ModelProblem("Ollama sent an answer that cannot be read") from None
        if answer.get("done_reason") == "length":
            raise ModelProblem("the local model did not finish its answer")
        return text


class Claude:
    external = True

    def __init__(self, name: str, client=None):
        self.name = name
        if client is None:
            try:
                import anthropic
            except ImportError:
                raise SettingsError('the Claude assistant needs one more package: pip install -e ".[claude]"') from None
            client = anthropic.Anthropic(timeout=80, max_retries=1)  # finds the API key or sign-in by itself
        self._client = client

    def ask(self, system: str, prompt: str, schema: dict) -> str:
        import anthropic

        # If this model declines a harmless security question, let Anthropic pass it to another one of its models
        fallback = {} if "haiku" in self.name else {
            "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            r = self._client.beta.messages.create(
                model=self.name, max_tokens=16_000, system=system, messages=[{"role": "user", "content": prompt}],
                output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}}, **fallback)
        except anthropic.AuthenticationError:
            raise ModelProblem("Anthropic refused the API key") from None
        except anthropic.RateLimitError:
            raise ModelProblem("Anthropic is receiving too many requests from this account") from None
        except anthropic.APIStatusError as e:
            raise ModelProblem(f"Anthropic answered with error {e.status_code}") from None
        except anthropic.APIConnectionError:
            raise ModelProblem("Anthropic cannot be reached") from None
        except (anthropic.AnthropicError, TypeError):  # raised before anything is sent, when no key is set
            raise ModelProblem("no API key or sign-in for Anthropic was found") from None
        if r.stop_reason != "end_turn":
            raise ModelProblem("the model declined to answer" if r.stop_reason == "refusal"
                               else f"the model stopped early ({r.stop_reason})")
        text = next((b.text for b in reversed(r.content) if b.type == "text"), None)
        if text is None:
            raise ModelProblem("the model sent an empty answer")
        return text


def model_from(settings: Settings) -> Model | None:
    """None means the built-in writer, which needs no model."""
    if settings.assistant == "ollama":
        return Ollama(settings.assistant_model, settings.ollama_url)
    if settings.assistant == "claude":
        return Claude(settings.assistant_model or CLAUDE_DEFAULT)
    return None
