"""Asks an OPA server to judge the security gates.

OPA (Open Policy Agent) keeps rules outside the program, in files such as policies/gates.rego. A security team can then
change a rule, test it and see it take effect without a new release of TrustTrace.

When OPA cannot answer, there is NO verdict. Falling back to the built-in rules would quietly apply a policy that
the security team may have tightened.
"""

from __future__ import annotations

import hashlib
import json

import httpx

from ..engine.gates import FAIL, NOT_APPLICABLE, PASS, WAITING, Gate
from ..tracing import step

DECISION = "/v1/data/trusttrace/gates/decisions"
STATUSES = {PASS, FAIL, WAITING, NOT_APPLICABLE}


class PolicyUnavailable(RuntimeError):
    pass


class OpaPolicy:
    def __init__(self, url: str, client: httpx.Client | None = None):
        self._client = client or httpx.Client(base_url=url, timeout=5, trust_env=False)

    def __call__(self, facts: dict) -> list[Gate]:
        answer = self._ask("POST", DECISION, {"input": facts})
        try:
            gates = [Gate(g["id"], g["title"], g["status"], tuple(g["reasons"])) for g in answer["result"]]
        except (KeyError, TypeError):
            # OPA answers {} when the policy is not loaded. That must never look like "no gate failed"
            raise PolicyUnavailable("the policy server has no usable gate policy, so there is no verdict") from None
        texts = [x for g in gates for x in (g.id, g.title, *g.reasons)]
        if not gates or not {g.status for g in gates} <= STATUSES or not all(isinstance(x, str) for x in texts):
            raise PolicyUnavailable("the policy server gave an answer that makes no sense, so there is no verdict")
        return gates

    @property
    def name(self) -> str:
        """Names the exact rules by their hash, so a recorded assessment shows which version judged it."""
        try:
            files = sorted((p["id"], p["raw"]) for p in self._ask("GET", "/v1/policies")["result"])
        except (KeyError, TypeError):
            raise PolicyUnavailable("the policy server does not say which policy it uses") from None
        return "OPA policy " + hashlib.sha256(json.dumps(files).encode()).hexdigest()[:12]

    def _ask(self, method: str, path: str, body: dict | None = None) -> dict:
        try:
            with step("ask policy server"):
                answer = self._client.request(method, path, json=body)
                answer.raise_for_status()
                return answer.json()
        except (httpx.HTTPError, ValueError):
            raise PolicyUnavailable("the policy server gave no answer, so there is no verdict") from None


def policy_from(url: str) -> OpaPolicy | None:
    return OpaPolicy(url) if url else None
