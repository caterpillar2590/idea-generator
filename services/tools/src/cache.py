import hashlib
import json
import time
from typing import Any, Callable, Dict, Optional, Tuple


def cache_key(url: str) -> str:
    return "fetch:" + hashlib.sha256(url.encode()).hexdigest()[:32]


class MemoryCache:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self._d: Dict[str, Tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        hit = self._d.get(key)
        if not hit or hit[0] <= self.clock():
            self._d.pop(key, None)
            return None
        return hit[1]

    def set(self, key: str, value: Any, ttl: int) -> None:
        self._d[key] = (self.clock() + ttl, value)


class RedisCache:
    def __init__(self, redis):
        self.r = redis

    def get(self, key: str) -> Optional[Any]:
        raw = self.r.get(key)
        return None if raw is None else json.loads(raw)

    def set(self, key: str, value: Any, ttl: int) -> None:
        self.r.set(key, json.dumps(value), ex=ttl)
