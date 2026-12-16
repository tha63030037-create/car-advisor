# -*- coding: utf-8 -*-
"""Small in-memory sliding-window rate limiter (per client IP).

Best-effort on serverless: each warm instance keeps its own counters, which is enough to
stop a runaway script from burning the LLM quota. Keys expire as their window passes."""
import threading
import time
from collections import defaultdict, deque
from fastapi import HTTPException, Request

_lock = threading.Lock()
_hits: dict = defaultdict(deque)
_MAX_KEYS = 5000


def client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check(request: Request, bucket: str, limit: int, window_s: int, who: str | None = None) -> None:
    """Raise 429 when this IP (or `who`, e.g. a device's session id) made more than `limit` calls
    to `bucket` in the last `window_s` seconds."""
    key = f"{bucket}:{who if who is not None else client_ip(request)}"
    now = time.monotonic()
    with _lock:
        if len(_hits) > _MAX_KEYS:
            for k in [k for k, q in _hits.items() if not q or now - q[-1] > window_s]:
                _hits.pop(k, None)
        q = _hits[key]
        while q and now - q[0] > window_s:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(
                status_code=429,
                detail="ส่งคำขอถี่เกินไป กรุณารอสักครู่แล้วลองใหม่",
                headers={"Retry-After": str(window_s)},
            )
        q.append(now)
