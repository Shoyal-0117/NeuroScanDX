"""Limit how often one address can request an analysis.

Counts are kept in memory, which is enough for one server process. Several servers would need a
shared store such as Redis.
"""

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

WINDOW_SECONDS = 60


class RateLimiter:
    def __init__(self, limit: int, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.clock = clock
        self.requests: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, address: str) -> bool:
        now = self.clock()
        with self.lock:
            # Forget old requests from everyone, so memory cannot grow without end.
            for key in list(self.requests):
                times = self.requests[key]
                while times and now - times[0] >= WINDOW_SECONDS:
                    times.popleft()
                if not times:
                    del self.requests[key]
            if len(self.requests[address]) >= self.limit:
                return False
            self.requests[address].append(now)
            return True
