"""Request-size and authentication boundary regressions."""

import asyncio
import json

from fastapi.testclient import TestClient
import pytest

from groundwork.config import Settings
from server.app import ServerConfig, create_app
from server.middleware import BodyLimitMiddleware


def scope(method="POST", headers=None):
    return {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "http", "path": "/api/runs", "raw_path": b"/api/runs",
        "query_string": b"", "root_path": "", "headers": headers or [],
        "server": ("testserver", 80), "client": ("127.0.0.1", 12345),
    }


def invoke(app, incoming, *, request_scope=None, max_bytes=16_384):
    sent = []
    iterator = iter(incoming)

    async def receive():
        return next(iterator)

    async def send(message):
        sent.append(message)

    asyncio.run(BodyLimitMiddleware(app, max_bytes=max_bytes)(request_scope or scope(), receive, send))
    return sent


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH"])
def test_chunked_body_overflow_is_rejected_before_application(method):
    calls = []

    async def app(*args):
        calls.append(args)

    sent = invoke(app, [
        {"type": "http.request", "body": b"a" * 10_000, "more_body": True},
        {"type": "http.request", "body": b"b" * 7_000, "more_body": False},
    ], request_scope=scope(method))
    assert not calls
    assert sent[0]["status"] == 413
    assert json.loads(sent[1]["body"]) == {"detail": "Request is too large."}


def test_understated_content_length_cannot_bypass_received_byte_limit():
    async def app(*_args):
        pytest.fail("The oversized request reached the application")

    sent = invoke(app, [
        {"type": "http.request", "body": b"x" * 16_385, "more_body": False},
    ], request_scope=scope(headers=[(b"content-length", b"1")]))
    assert sent[0]["status"] == 413


def test_exact_limit_replays_full_body_and_preserves_later_disconnect():
    observed = []

    async def app(_scope, receive, _send):
        observed.append(await receive())
        observed.append(await receive())

    sent = invoke(app, [
        {"type": "http.request", "body": b"a" * 8_000, "more_body": True},
        {"type": "http.request", "body": b"b" * 8_384, "more_body": False},
        {"type": "http.disconnect"},
    ])
    assert not sent
    assert observed == [
        {"type": "http.request", "body": b"a" * 8_000 + b"b" * 8_384, "more_body": False},
        {"type": "http.disconnect"},
    ]


def test_successful_body_does_not_invent_an_early_disconnect():
    async def exercise():
        body_read = False
        allow_disconnect = asyncio.Event()
        post_body_receive_started = asyncio.Event()
        calls = 0

        async def receive():
            nonlocal calls
            calls += 1
            if calls == 1:
                return {"type": "http.request", "body": b"{}", "more_body": False}
            post_body_receive_started.set()
            await allow_disconnect.wait()
            return {"type": "http.disconnect"}

        async def send(_message):
            pass

        async def app(_scope, replay, _send):
            nonlocal body_read
            assert (await replay())["body"] == b"{}"
            body_read = True
            assert (await replay())["type"] == "http.disconnect"

        task = asyncio.create_task(BodyLimitMiddleware(app)(scope(), receive, send))
        await asyncio.wait_for(post_body_receive_started.wait(), timeout=1)
        assert body_read and not task.done()
        allow_disconnect.set()
        await asyncio.wait_for(task, timeout=1)

    asyncio.run(exercise())


def test_partial_body_disconnect_is_preserved_without_a_fake_complete_request():
    observed = []

    async def app(_scope, receive, _send):
        observed.extend([await receive(), await receive()])

    sent = invoke(app, [
        {"type": "http.request", "body": b'{"partial":', "more_body": True},
        {"type": "http.disconnect"},
    ])
    assert not sent
    assert observed == [
        {"type": "http.request", "body": b'{"partial":', "more_body": True},
        {"type": "http.disconnect"},
    ]


def test_disconnect_before_any_body_is_forwarded_directly():
    observed = []

    async def app(_scope, receive, _send):
        observed.append(await receive())

    invoke(app, [{"type": "http.disconnect"}])
    assert observed == [{"type": "http.disconnect"}]


@pytest.mark.parametrize("request_scope", [scope("GET"), {"type": "websocket", "path": "/socket"}])
def test_get_static_and_non_http_scopes_are_not_buffered(request_scope):
    calls = []

    async def receive():
        pytest.fail("The middleware must not consume a passthrough request")

    async def send(_message):
        pass

    async def app(actual_scope, actual_receive, actual_send):
        calls.append(actual_scope)
        assert actual_receive is receive
        assert actual_send is send

    asyncio.run(BodyLimitMiddleware(app)(request_scope, receive, send))
    assert calls == [request_scope]


def test_non_ascii_live_access_token_returns_401_not_a_server_error(tmp_path):
    config = ServerConfig(
        data_dir=tmp_path, owner_token="ascii-owner-token-for-this-test", allow_live=True,
    )
    settings = Settings(gemini_api_key="test-gemini", tavily_api_key="test-tavily")
    with TestClient(create_app(settings=settings, config=config)) as client:
        response = client.post(
            "/api/runs",
            json={"mode": "live", "provider": "gemini", "topic": "Compare two database designs."},
            headers=[(b"x-groundwork-token", "caf\u00e9".encode("utf-8"))],
        )
    assert response.status_code == 401
    assert "token" in response.json()["detail"]
