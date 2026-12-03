"""In-memory token-bucket rate limiter keyed by client address."""
from __future__ import annotations

import threading
import time
from typing import Callable

MAX_TRACKED_CLIENTS = 10_000


class RateLimiter:
    """Each client gets `capacity` requests, refilled at `refill_per_second`."""

    def __init__(self, capacity: int = 20, refill_per_second: float = 0.5,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.capacity = capacity
        self.refill = refill_per_second
        self._clock = clock
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        """Spend one token for `key`; False when its bucket is empty."""
        now = self._clock()
        with self._lock:
            if len(self._buckets) > MAX_TRACKED_CLIENTS:
                self._evict_full(now)
            tokens, last = self._buckets.get(key, (float(self.capacity), now))
            tokens = min(self.capacity, tokens + (now - last) * self.refill)
            allowed = tokens >= 1
            self._buckets[key] = (tokens - 1 if allowed else tokens, now)
            return allowed

    def _evict_full(self, now: float) -> None:
        """Drop clients whose bucket has fully refilled (they are idle)."""
        idle_after = self.capacity / self.refill
        self._buckets = {k: v for k, v in self._buckets.items() if now - v[1] < idle_after}
