"""ASGI rate-limiting middleware with RFC RateLimit headers."""

from __future__ import annotations

import time


class SlidingWindowLimiter:
    def __init__(self, limit=100, window_seconds=60, clock=time.time):
        if limit < 1 or window_seconds <= 0:
            raise ValueError("limit and window must be positive")
        self.limit = int(limit)
        self.window_seconds = float(window_seconds)
        self.clock = clock
        self._events = {}

    def check(self, key):
        now = float(self.clock())
        cutoff = now - self.window_seconds
        events = [t for t in self._events.get(key, []) if t > cutoff]
        if len(events) >= self.limit:
            oldest = events[0]
            self._events[key] = events
            return {
                "allowed": False,
                "remaining": 0,
                "retry_after": max(1, int(oldest + self.window_seconds - now) + 1),
                "reset_at": int(oldest + self.window_seconds),
            }
        events.append(now)
        self._events[key] = events
        return {
            "allowed": True,
            "remaining": self.limit - len(events),
            "retry_after": 0,
            "reset_at": int(events[0] + self.window_seconds) if events else int(now),
        }


def rate_limit_headers(decision, limit):
    return [
        (b"x-ratelimit-limit", str(limit).encode()),
        (b"x-ratelimit-remaining", str(decision["remaining"]).encode()),
        (b"x-ratelimit-reset", str(decision["reset_at"]).encode()),
    ]


def client_key(scope, mode="ip"):
    headers = {
        k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])
    }
    ip = headers.get("x-forwarded-for", "").split(",")[0].strip() or headers.get("x-real-ip", "")
    if not ip:
        peer = scope.get("client") or ("unknown", 0)
        ip = peer[0] if peer else "unknown"
    path = scope.get("path", "/")
    if mode == "ip":
        return ip
    if mode == "path":
        return path
    return f"{ip}:{path}"


class RateLimitMiddleware:
    def __init__(self, app, limit=100, window_seconds=60, mode="ip-path", clock=time.time):
        self.app = app
        self.limiter = SlidingWindowLimiter(limit, window_seconds, clock=clock)
        self.mode = mode
        self.limit = int(limit)

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        decision = self.limiter.check(client_key(scope, self.mode))
        headers = rate_limit_headers(decision, self.limit)
        if not decision["allowed"]:
            headers.append((b"retry-after", str(decision["retry_after"]).encode()))
            await send({"type": "http.response.start", "status": 429, "headers": headers})
            await send({"type": "http.response.body", "body": b'{"error":"rate limit exceeded"}'})
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                merged = list(message.get("headers") or []) + headers
                message = {**message, "headers": merged}
            await send(message)

        await self.app(scope, receive, send_with_headers)
