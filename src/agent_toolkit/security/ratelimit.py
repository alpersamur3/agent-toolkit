"""Token-bucket rate limiter."""
from __future__ import annotations
import time
from threading import Lock

from ..config import get


class _Bucket:
    def __init__(self, rate_per_sec: float):
        self.rate = max(0.001, rate_per_sec)
        self.tokens = rate_per_sec
        self.last = time.monotonic()
        self.lock = Lock()

    def take(self, n: float = 1.0) -> bool:
        with self.lock:
            now = time.monotonic()
            self.tokens = min(self.rate, self.tokens + (now - self.last) * self.rate)
            self.last = now
            if self.tokens >= n:
                self.tokens -= n
                return True
            return False


_buckets: dict[str, _Bucket] = {}


def _bucket(name: str, default_rate: float) -> _Bucket:
    if name not in _buckets:
        rate = float(get(f"rate_limit.{name}", default_rate))
        _buckets[name] = _Bucket(rate)
    return _buckets[name]


def check(category: str) -> None:
    """Raise RuntimeError if rate exceeded."""
    if get("permission_level", "standard") == "bypass":
        return
    defaults = {"input_events": 50, "shell_commands": 10}
    rate = defaults.get(category, 100)
    b = _bucket(category, rate)
    if not b.take(1):
        raise RuntimeError(f"Rate limit exceeded for '{category}' (max {b.rate}/s)")
