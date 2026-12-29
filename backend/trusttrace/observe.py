"""Shows what the running API is doing: one log line per request, a reference for every error, and simple counters.

Three rules: never log what was sent (it could be a password), log the pattern of an address and not the address itself
(`/identities/{id}`, so nobody's name ends up in a log file), and never show a visitor the inside of an error.

The log is for operating the program. Who did what is recorded in the audit log, which is a different thing.
"""

from __future__ import annotations

import json
import logging
import secrets
import sys
import time
import traceback
from collections import Counter, deque
from contextvars import ContextVar
from datetime import UTC, datetime
from threading import Lock

from .tracing import current_trace, failed, request_span

log = logging.getLogger("trusttrace")
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonLines(logging.Formatter):
    """One JSON object per line, so that a program can search the log."""

    def format(self, record: logging.LogRecord) -> str:
        line = {"at": datetime.fromtimestamp(record.created, UTC).isoformat(), "level": record.levelname.lower(),
                "event": record.getMessage(), "request": request_id.get(),
                "trace_id": current_trace(), **getattr(record, "fields", {})}
        return json.dumps({k: v for k, v in line.items() if v is not None}, default=str)


class TextLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields = " ".join(f"{k}={v}" for k, v in getattr(record, "fields", {}).items() if v is not None)
        return f"{datetime.now():%H:%M:%S} {record.levelname.lower():7} {record.getMessage()} {fields}"


def configure_logging(style: str) -> None:
    for old in [h for h in log.handlers if getattr(h, "ours", False)]:
        log.removeHandler(old)
    handler = logging.StreamHandler(sys.stdout)
    handler.ours = True
    handler.setFormatter(TextLines() if style == "text" else JsonLines())
    log.addHandler(handler)
    log.setLevel(logging.INFO)


def event(name: str, level: int = logging.INFO, **fields) -> None:
    log.log(level, name, extra={"fields": fields})


class Monitor:
    """Counts since the last start. Kept in memory on purpose: the log is the lasting record."""

    def __init__(self) -> None:
        self._lock, self.started = Lock(), datetime.now(UTC)
        self._count: Counter[str] = Counter()
        self._failed: Counter[str] = Counter()
        self._total_ms: Counter[str] = Counter()
        self._slowest: dict[str, float] = {}
        self._errors: deque[dict] = deque(maxlen=50)

    def note(self, route: str, status: int, ms: float) -> None:
        with self._lock:
            self._count[route] += 1
            self._failed[route] += status >= 500
            self._total_ms[route] += ms
            self._slowest[route] = max(ms, self._slowest.get(route, 0))

    def error(self, route: str, reference: str, kind: str) -> None:
        with self._lock:
            self._errors.appendleft({"at": datetime.now(UTC), "reference": reference, "route": route, "kind": kind})

    def report(self) -> dict:
        with self._lock:
            return {"since": self.started, "requests": sum(self._count.values()), "failed": sum(self._failed.values()),
                    "routes": [{"route": r, "requests": n, "failed": self._failed[r],
                                "average_ms": round(self._total_ms[r] / n, 1), "slowest_ms": round(self._slowest[r], 1)}
                               for r, n in self._count.most_common()],
                    "recent_errors": list(self._errors)}

    def middleware(self, app):
        """Wraps every request. Written for the plain ASGI interface, which also sees requests that fail halfway."""

        async def wrapped(scope, receive, send) -> None:
            if scope["type"] != "http":
                await app(scope, receive, send)
                return
            with request_span(scope["method"], scope["headers"]) as span:
                await watched(scope, receive, send, span)

        async def watched(scope, receive, send, span) -> None:
            reference, started, status = secrets.token_hex(6), time.perf_counter(), 0
            token = request_id.set(reference)

            async def answer(message) -> None:
                nonlocal status
                if message["type"] == "http.response.start":
                    status = message["status"]
                    message = {**message, "headers": [*message["headers"], (b"x-request-id", reference.encode())]}
                await send(message)

            try:
                try:
                    await app(scope, receive, answer)
                except Exception as e:
                    route = _route(scope)
                    failed(span, type(e).__name__)
                    self.error(route, reference, type(e).__name__)
                    event("error", logging.ERROR, route=route, kind=type(e).__name__,
                          trace="".join(traceback.format_exception(e)))
                    if status:  # the answer had already begun, so it cannot be replaced any more
                        raise
                    body = {"detail": f"Something went wrong on the server. Reference for the administrator: {reference}"}
                    await answer({"type": "http.response.start", "status": 500,
                                  "headers": [(b"content-type", b"application/json")]})
                    await send({"type": "http.response.body", "body": json.dumps(body).encode()})
            finally:
                route, ms = _route(scope), (time.perf_counter() - started) * 1000
                span.update_name(route)
                span.set_attributes({"http.request.method": scope["method"], "http.route": route.partition(" ")[2],
                                     "http.response.status_code": status or 500})
                self.note(route, status or 500, ms)
                quiet = route == "GET /health" and status == 200  # asked every few seconds by Docker
                event("request", logging.DEBUG if quiet else logging.INFO, route=route, status=status or 500,
                      ms=round(ms, 1), user=scope.get("state", {}).get("user"))
                request_id.reset(token)

        return wrapped


def _route(scope) -> str:
    known = getattr(scope.get("route"), "path", None)
    return f"{scope['method']} {known}" if known else "unknown address"
