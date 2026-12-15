# net-rate-limiter-http

ASGI rate-limiting middleware with a sliding-window limiter emitting `RateLimit-*` and `Retry-After` headers. Built with Python for networking, protocols, proxies, and parsers, it is designed to run locally and be exercised entirely offline in tests.

## Problem

Per-IP/path limits need cheap, correct windows at the edge of an ASGI app. This middleware checks before calling downstream and annotates every response with quota headers.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Demo limiting locally:

```bash
net-rate-limiter-http --limit 2 --requests 4 --json
```

3. Wrap an ASGI app:

```bash
python3 -c "from net_rate_limiter_http import RateLimitMiddleware; print(RateLimitMiddleware)"
```

## Architecture

The limiter keeps per-key timestamps inside the window (injectable clock for tests); keys derive from forwarded IP and/or path. Allowed responses gain `x-ratelimit-limit/remaining/reset`; denied requests short-circuit to 429 with `retry-after`.

## Usage

```python
from net_rate_limiter_http import RateLimitMiddleware

app = RateLimitMiddleware(app, limit=100, window_seconds=60)
```

CLI flags: `--limit`, `--requests`, and `--json`.

## License

Apache-2.0. See [LICENSE](LICENSE).
