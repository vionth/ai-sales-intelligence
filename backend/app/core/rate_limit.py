"""A sliding-window limit kept in memory, which is enough while the API runs as one process."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException

_hits: dict[str, deque[float]] = defaultdict(deque)


def limit(key: str, allowed: int, seconds: int) -> None:
    now = time.monotonic()
    hits = _hits[key]
    while hits and now - hits[0] >= seconds:
        hits.popleft()
    if len(hits) >= allowed:
        raise HTTPException(429, "Too many attempts. Wait a little and try again")
    hits.append(now)


def reset_limits() -> None:
    _hits.clear()
