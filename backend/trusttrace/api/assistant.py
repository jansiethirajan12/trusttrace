"""The research assistant. It explains results that were already calculated, and it can change nothing."""

from __future__ import annotations

from datetime import datetime
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, Field

from ..assistant.answer import BUILT_IN, answer
from ..assistant.facts import Dossier, about_changes, about_company, about_fixes, about_identity
from ..assistant.models import ModelProblem
from ..db.records import audit
from ..engine.findings import investigate
from ..engine.graph import compare, graph_at
from ..engine.remediation import ContainmentLab
from ..tracing import step
from .analysis import Analysis, current
from .company import known_date
from .guard import Simulator, Viewer
from .people import Body

router = APIRouter(prefix="/assistant", tags=["assistant"])
Now = Annotated[Analysis, Depends(current)]
ONLY_ABOUT_ONE = ("explain", "trade-offs", "hypotheses", "next-evidence")
_places = BoundedSemaphore(2)  # models are slow and may cost money, so only a few questions run at once


class Writer(BaseModel):
    name: str
    is_model: bool
    leaves_computer: bool


class Asked(Body):
    task: Literal["explain", "briefing", "compare", "trade-offs", "hypotheses", "next-evidence", "question"]
    identity: str | None = None
    since: AwareDatetime | None = None
    until: AwareDatetime | None = None
    question: str = Field("", max_length=500)


class StatementOut(BaseModel):
    text: str
    kind: Literal["fact", "hypothesis", "next-step"]
    status: str
    sources: list[str]


class WithheldOut(BaseModel):
    text: str
    reason: str


class FactOut(BaseModel):
    id: str
    status: str
    text: str
    evidence: list[str]


class AnswerOut(BaseModel):
    task: str
    about: str
    writer: str
    note: str
    statements: list[StatementOut]
    withheld: list[WithheldOut]
    facts: list[FactOut]


@router.get("")
def writer(request: Request, _: Viewer) -> Writer:
    """Who writes the answers, and whether the facts leave this computer for that."""
    model = request.app.state.model
    return Writer(name=model.name if model else BUILT_IN, is_model=model is not None,
                  leaves_computer=bool(model and model.external))


def _dossier(sent: Asked, a: Analysis) -> Dossier:
    line = a.cfg.drift_alert
    if sent.task == "compare":
        if sent.since is None:
            raise HTTPException(422, "a comparison needs a first date")
        until: datetime = known_date(a, sent.until) if sent.until else a.world.now
        if sent.since >= until:
            raise HTTPException(422, "the first date must be earlier than the second")
        changes = compare(graph_at(a.found, sent.since), graph_at(a.found, until))
        return about_changes(a.world, changes, a.stories, sent.since, until)
    if sent.identity:
        who = a.identity(sent.identity)
        if sent.task == "trade-offs":
            return about_fixes(who, ContainmentLab(a.world, who, a.cfg))
        return about_identity(a.world, investigate(a.found, who, a.cfg), a.stories.get(who), line)
    if sent.task in ONLY_ABOUT_ONE:
        raise HTTPException(422, "choose an identity first")
    return about_company(a.found, a.stories, a.debt, line)


@router.post("/answers")
def ask(sent: Asked, request: Request, account: Simulator, a: Now) -> AnswerOut:
    """Facts in, checked sentences out. The answer is not stored and can never become a finding."""
    model = request.app.state.model
    if sent.task == "question":
        if not sent.question.strip():
            raise HTTPException(422, "write a question first")
        if model is None:
            raise HTTPException(422, "answering your own questions needs an AI model; see .env.example")
    dossier = _dossier(sent, a)
    names = [x for n in a.world.nodes.values() for x in (n.id, n.name)]
    if model and not _places.acquire(blocking=False):
        raise HTTPException(429, "the assistant is busy with other questions, try again in a moment")
    try:
        with step("write answer", task=sent.task, uses_model=model is not None):
            result = answer(sent.task, dossier, names, model, sent.question.strip())
    except ModelProblem as problem:
        raise HTTPException(503, f"no answer: {problem}") from None
    finally:
        if model:
            _places.release()
    # The question itself is not logged: people may type anything into it
    with request.app.state.db.begin() as conn:
        audit(conn, account.username, "assistant.asked", dossier.about, task=sent.task, writer=result.writer,
              shown=len(result.statements), withheld=len(result.withheld))
    return AnswerOut.model_validate(result, from_attributes=True)
