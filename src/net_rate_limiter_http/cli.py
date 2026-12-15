"""CLI for net-rate-limiter-http."""

from __future__ import annotations

import argparse
import asyncio
import json

from . import __version__
from .core import RateLimitMiddleware


async def _ok_app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def build_parser():
    p = argparse.ArgumentParser(
        prog="net-rate-limiter-http", description="Demo ASGI rate limiting."
    )
    p.add_argument("--limit", type=int, default=2)
    p.add_argument("--requests", type=int, default=4)
    p.add_argument("--json", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    app = RateLimitMiddleware(_ok_app, limit=args.limit)
    statuses = []

    async def run():
        for _ in range(args.requests):
            sent = []

            async def receive():
                return {"type": "http.request", "body": b""}

            async def send(message, _sent=sent):
                _sent.append(message)

            scope = {
                "type": "http",
                "method": "GET",
                "path": "/",
                "headers": [(b"x-forwarded-for", b"1.2.3.4")],
            }
            await app(scope, receive, send)
            statuses.append(sent[0]["status"])

    asyncio.run(run())
    print(json.dumps({"statuses": statuses}) if args.json else statuses)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
