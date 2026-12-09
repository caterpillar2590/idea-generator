"""Per-domain token bucket. A caller either waits a short time or gets a 429
with Retry-After. Rate limits are per pod: run the tool layer with 1 replica
(or move the buckets to Redis) so the limit is global."""
import math
import threading
import time
from typing import Callable, Dict

from .errors import ToolError


class RateLimiter:
    def __init__(self, rates: Dict[str, dict], max_wait: float = 5.0,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self.rates = {k: {"rate": float(v["rate_per_sec"]), "burst": float(v["burst"])} for k, v in rates.items()}
        self.max_wait, self.clock, self.sleep = max_wait, clock, sleep
        self._state: Dict[str, dict] = {}
        self._lock = threading.Lock()

    def set_crawl_delay(self, key: str, delay_seconds: float) -> None:
        """robots.txt Crawl-delay can only slow us down, never speed us up."""
        if delay_seconds > 0 and key in self.rates:
            self.rates[key]["rate"] = min(self.rates[key]["rate"], 1.0 / delay_seconds)

    def acquire(self, key: str) -> float:
        cfg = self.rates[key]
        with self._lock:
            now = self.clock()
            st = self._state.setdefault(key, {"tokens": cfg["burst"], "last": now})
            st["tokens"] = min(cfg["burst"], st["tokens"] + (now - st["last"]) * cfg["rate"])
            st["last"] = now
            if st["tokens"] >= 1:
                st["tokens"] -= 1
                return 0.0
            wait = (1 - st["tokens"]) / cfg["rate"]
            if wait > self.max_wait:
                raise ToolError("rate_limited", f"rate limit for {key}; retry later", 429,
                                retry_after=math.ceil(wait))
            st["tokens"] -= 1          # reserve the slot, then wait for it
        self.sleep(wait)
        return wait
