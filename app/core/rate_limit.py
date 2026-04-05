import time
import threading
from collections import defaultdict, deque
from typing import Deque

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from app.config import settings


# Thread-safe sliding window rate limiter using in-memory store
_lock = threading.Lock()
_windows: dict[str, Deque[float]] = defaultdict(deque)

# Per-endpoint rate limit config: (max_requests, window_seconds)
RATE_LIMITS: dict[str, tuple[int, int]] = {
    "POST:/auth/login": (5, 60),
    "POST:/auth/register": (3, 60),
    "DEFAULT": (60, 60),
}


def _get_limit_key(request: Request) -> tuple[str, int, int]:
    """Return (bucket_key, max_requests, window_seconds) for the request."""
    client_ip = request.client.host if request.client else "unknown"
    endpoint_key = f"{request.method}:{request.url.path}"

    if endpoint_key in RATE_LIMITS:
        max_requests, window_seconds = RATE_LIMITS[endpoint_key]
    else:
        max_requests, window_seconds = RATE_LIMITS["DEFAULT"]

    bucket = f"{client_ip}:{endpoint_key}"
    return bucket, max_requests, window_seconds


def check_rate_limit(request: Request) -> tuple[bool, int]:
    """
    Check if request is within rate limits.
    Returns (allowed, retry_after_seconds).
    """
    if not settings.RATE_LIMIT_ENABLED:
        return True, 0

    bucket, max_requests, window_seconds = _get_limit_key(request)
    now = time.monotonic()
    cutoff = now - window_seconds

    with _lock:
        window = _windows[bucket]

        # Evict old entries outside the window
        while window and window[0] <= cutoff:
            window.popleft()

        if len(window) >= max_requests:
            # Retry-After = time until the oldest entry leaves the window
            retry_after = int(window[0] - cutoff) + 1
            return False, retry_after

        window.append(now)
        return True, 0


async def rate_limit_middleware(request: Request, call_next):
    """FastAPI middleware that enforces rate limits."""
    allowed, retry_after = check_rate_limit(request)
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests. Please slow down.", "code": "RATE_LIMIT_EXCEEDED"},
            headers={"Retry-After": str(retry_after)},
        )
    response = await call_next(request)
    return response
