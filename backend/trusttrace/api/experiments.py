"""Research Lab: run a small experiment and read the outcome. The measuring happens in a separate process.

That process works with the right answers of the made-up companies. They must not mix with the answers this one gives, so only
settings go in and only finished numbers come out. It can also be stopped, and it does not slow the website down.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock, Thread, Timer
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..db.records import audit
from ..db.tables import experiments
from ..observe import event
from ..research.experiments import CAUTION, LAST_SEED, MOST_COMPANIES, Settings, as_dict, render
from ..research.results import fingerprint
from .guard import Simulator, Viewer
from .people import Body

router = APIRouter(prefix="/research/experiments", tags=["research"])
FOLDER = Path(__file__).resolve().parents[2]
LIMIT_SECONDS = 600
KEPT = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "LANG", "PYTHONPATH")  # everything else, passwords included, stays here
Loss = Annotated[int, Field(ge=0, le=90, description="percent")]


class Chosen(Body):
    problems: Literal["random", "company"] = "random"
    first: int = Field(1, ge=1, le=LAST_SEED, description="number of the first made-up company")
    companies: int = Field(3, ge=1, le=MOST_COMPANIES)
    lost_events: Loss = 0
    lost_traces: Loss = 0
    lost_approvals: Loss = 0


class Running(BaseModel):
    settings: Chosen
    by: str
    done: int
    of: int


class Row(BaseModel):
    id: int
    at: datetime
    by: str
    settings: Chosen
    same_code: bool


class Overview(BaseModel):
    caution: str
    running: Running | None
    problem: str | None
    done: list[Row]


class Bench:
    """One experiment at a time. While it runs it lives only in memory; it is stored when it is finished."""

    def __init__(self, db: sa.Engine):
        self.db, self._lock = db, Lock()
        self.running: dict | None = None
        self.problem: str | None = None
        self._process: subprocess.Popen | None = None
        atexit.register(self.stop)

    def start(self, settings: Settings, by: str) -> bool:
        with self._lock:
            if self.running:
                return False
            self.running = {"settings": as_dict(settings), "by": by, "done": 0, "of": settings.measurements}
            self.problem = None
        Thread(target=self._work, args=(settings, by), daemon=True).start()
        return True

    def stop(self) -> None:
        if self._process and self._process.poll() is None:
            self._process.kill()

    def _work(self, settings: Settings, by: str) -> None:
        problem = None
        try:
            result = self._measure(settings)
            with self.db.begin() as conn:
                made = conn.execute(sa.insert(experiments).values(
                    at=datetime.now(UTC), by=by, settings=as_dict(settings), result=result, fingerprint=fingerprint()))
                audit(conn, by, "experiment.finished", str(made.inserted_primary_key[0]))
        except Exception as e:  # nobody is waiting for this thread, so the reason must be kept for the screen
            event("experiment failed", logging.ERROR, kind=type(e).__name__, reason=str(e)[:500])
            problem = "The last experiment did not finish, so it has no result. The log of the API says why."
        with self._lock:
            self.running, self.problem = None, problem

    def _measure(self, settings: Settings) -> dict:
        command = [sys.executable, *settings.command().split()[1:]]
        self._process = subprocess.Popen(
            command, cwd=FOLDER, env={k: v for k, v in os.environ.items() if k.upper() in KEPT}, text=True,
            encoding="utf-8", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        clock = Timer(LIMIT_SECONDS, self.stop)
        clock.start()
        last, result = "", None
        try:
            for line in self._process.stdout:
                last = line.strip() or last
                said = json.loads(line) if line.startswith("{") else {}
                if "done" in said:
                    self.running = {**self.running, "done": said["done"], "of": said["of"]}
                result = said.get("result", result)
            if self._process.wait() or result is None:
                raise RuntimeError(f"the measuring process ended with code {self._process.returncode}: {last}")
        finally:
            clock.cancel()
        return result


def _one(request: Request, id: int) -> dict:
    with request.app.state.db.connect() as conn:
        row = conn.execute(sa.select(experiments).where(experiments.c.id == id)).mappings().first()
    if row is None:
        raise HTTPException(404, f"no experiment {id}")
    return {**row, "at": row["at"].isoformat()}


@router.get("")
def overview(request: Request, _: Viewer) -> Overview:
    """The running experiment, if there is one, and the finished ones, newest first."""
    bench, columns = request.app.state.bench, [c for c in experiments.c if c.name != "result"]
    running, problem = bench.running, bench.problem  # read before the finished ones, so that none can be missed in between
    with request.app.state.db.connect() as conn:
        rows = conn.execute(sa.select(*columns).order_by(experiments.c.id.desc()).limit(50)).mappings().all()
    now = fingerprint()
    return Overview(caution=CAUTION, running=running, problem=problem,
                    done=[Row(**{**r, "same_code": r["fingerprint"] == now}) for r in rows])


@router.post("", status_code=202)
def start(sent: Chosen, request: Request, account: Simulator) -> Running:
    """Starts an experiment. About 7 seconds per company, twice that if records are missing. One runs at a time."""
    try:
        settings = Settings(**sent.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    bench = request.app.state.bench
    if not bench.start(settings, account.username):
        raise HTTPException(409, "another experiment is running; wait until it is finished")
    with request.app.state.db.begin() as conn:
        audit(conn, account.username, "experiment.started", "", **as_dict(settings))
    return Running(settings=sent, by=account.username, done=0, of=settings.measurements)


@router.get("/{id}")
def experiment(id: int, request: Request, _: Viewer) -> dict:
    """One finished experiment with every single value."""
    return _one(request, id)


@router.get("/{id}/report", response_class=Response, responses={200: {"content": {"text/markdown": {}}}})
def report(id: int, request: Request, _: Viewer) -> Response:
    """The same as a readable report, with the command that repeats it."""
    return Response(render(_one(request, id)), media_type="text/markdown; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="trusttrace-experiment-{id}.md"'})
