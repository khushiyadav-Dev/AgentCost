"""Authentication and rate limiting for the gateway.

Two modes:
  AGENTCOST_REQUIRE_KEY=0  (default)  — open demo, every call is accepted and
                                        tagged as key "open"
  AGENTCOST_REQUIRE_KEY=1             — a valid X-API-Key header is required

Rate limit is a fixed window per key (or per client IP when the key is open):
  AGENTCOST_RATE_LIMIT  calls per minute, default 60
"""

import os
import time
from collections import defaultdict, deque

import db

REQUIRE_KEY = os.getenv("AGENTCOST_REQUIRE_KEY", "0") == "1"
RATE_LIMIT = int(os.getenv("AGENTCOST_RATE_LIMIT", "60"))

_hits: dict[str, deque] = defaultdict(deque)


class AuthError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail


def check(api_key: str | None, client_ip: str) -> str:
    """Returns the identity used for logging. Raises AuthError on failure."""
    if api_key:
        record = db.get_key(api_key)
        if not record:
            raise AuthError(401, "invalid or revoked API key")
        identity = api_key
    else:
        if REQUIRE_KEY:
            raise AuthError(401, "missing X-API-Key header")
        identity = "open"

    # fixed-window rate limit
    now = time.time()
    bucket = _hits[f"{identity}:{client_ip}"]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT:
        raise AuthError(429, f"rate limit: {RATE_LIMIT} calls per minute")
    bucket.append(now)

    if api_key:
        db.touch_key(api_key)
    return identity


def reset():
    """Used by tests."""
    _hits.clear()
