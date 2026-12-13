"""ASGI request boundaries that do not trust a client's Content-Length header."""

from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class BodyLimitMiddleware:
    """Buffer only a bounded POST/PUT/PATCH body before running the application.

    Request chunk boundaries are transport details, so successful bodies are
    replayed as one message. After that message, reads go back to the original
    receiver: finishing a body does not mean the client has disconnected.
    A disconnect before body completion is preserved for the downstream app.
    """

    METHODS = frozenset({"POST", "PUT", "PATCH"})

    def __init__(self, app: ASGIApp, max_bytes: int = 16_384) -> None:
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer.")
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method", "").upper() not in self.METHODS:
            await self.app(scope, receive, send)
            return

        async def reject() -> None:
            response = JSONResponse({"detail": "Request is too large."}, status_code=413)
            await response(scope, receive, send)

        # A declared oversized body can be rejected immediately. A missing,
        # understated, or malformed header never bypasses the actual byte cap.
        for key, value in scope.get("headers", []):
            if key.lower() == b"content-length":
                try:
                    declared_size = int(value)
                except (TypeError, ValueError):
                    continue
                if declared_size > self.max_bytes:
                    await reject()
                    return

        body = bytearray()
        saw_request = False
        disconnected = False
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                disconnected = True
                break
            if message["type"] != "http.request":
                raise RuntimeError("Unexpected ASGI message while reading an HTTP request body.")
            saw_request = True
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                await reject()
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        # Keep a single bounded message, not a list of chunks: an arbitrary
        # number of empty transport chunks cannot grow the replay buffer.
        buffered: Message | None = None
        if saw_request:
            buffered = {"type": "http.request", "body": bytes(body), "more_body": disconnected}
        body.clear()

        async def replay() -> Message:
            nonlocal buffered
            if buffered is not None:
                message = buffered
                buffered = None
                return message
            if disconnected:
                return {"type": "http.disconnect"}
            return await receive()

        await self.app(scope, replay, send)
