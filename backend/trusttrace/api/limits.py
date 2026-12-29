"""Refuses requests that no honest client sends, before any other code sees them."""

from __future__ import annotations

import json

MAX_BODY = 1_000_000  # bytes. The largest honest request, a planned change with full lists, stays well below


def limits(app):
    async def limited(scope, receive, send) -> None:
        if scope["type"] != "http":
            await app(scope, receive, send)
            return

        async def refuse(status: int, why: str) -> None:
            await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": json.dumps({"detail": why}).encode()})

        # PostgreSQL cannot store this character, so it would only cause an error later on
        if "\x00" in scope["path"] or b"%00" in scope["query_string"]:
            await refuse(400, "the address contains a character that is not allowed")
            return
        announced = dict(scope["headers"]).get(b"content-length", b"0")
        if announced.isdigit() and int(announced) > MAX_BODY:
            await refuse(413, "the request is too large")
            return
        # The announced size may be missing or false, so what really arrives is counted as well
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return  # the caller has gone
            body, more = body + message.get("body", b""), message.get("more_body", False)
            if len(body) > MAX_BODY:
                await refuse(413, "the request is too large")
                return
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        await app(scope, replay, send)

    return limited
