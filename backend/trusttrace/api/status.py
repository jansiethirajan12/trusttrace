"""How the running API is doing, for administrators."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel

from .guard import Manager

router = APIRouter(tags=["status"])


class RouteStatus(BaseModel):
    route: str
    requests: int
    failed: int
    average_ms: float
    slowest_ms: float


class RecentError(BaseModel):
    at: datetime
    reference: str
    route: str
    kind: str


class Status(BaseModel):
    since: datetime
    requests: int
    failed: int
    routes: list[RouteStatus]
    recent_errors: list[RecentError]


@router.get("/status")
def status(request: Request, _: Manager) -> Status:
    """Counts since the last start, and the latest errors. Look up a reference in the log to see its details."""
    return Status(**request.app.state.monitor.report())
