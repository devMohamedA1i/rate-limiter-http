import asyncio

from net_rate_limiter_http import RateLimitMiddleware, SlidingWindowLimiter
from net_rate_limiter_http.cli import main


async def ok_app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def call(app, headers=((b"x-forwarded-for", b"1.1.1.1"),)):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": "GET", "path": "/x", "headers": list(headers)}
    asyncio.run(app(scope, receive, send))
    return sent


def test_sliding_window():
    clock = [0.0]
    limiter = SlidingWindowLimiter(limit=2, window_seconds=60, clock=lambda: clock[0])
    assert limiter.check("k")["allowed"] is True
    assert limiter.check("k")["remaining"] == 0
    blocked = limiter.check("k")
    assert blocked["allowed"] is False and blocked["retry_after"] >= 1
    clock[0] = 61.0
    assert limiter.check("k")["allowed"] is True


def test_middleware_429_and_headers():
    clock = [0.0]
    app = RateLimitMiddleware(ok_app, limit=1, clock=lambda: clock[0])
    first = call(app)
    assert first[0]["status"] == 200
    headers = {k.decode(): v.decode() for k, v in first[0]["headers"]}
    assert headers["x-ratelimit-limit"] == "1"
    assert headers["x-ratelimit-remaining"] == "0"
    second = call(app)
    assert second[0]["status"] == 429


def test_cli(capsys):
    assert main(["--limit", "2", "--requests", "4", "--json"]) == 0
    assert "[200, 200, 429, 429]" in capsys.readouterr().out
