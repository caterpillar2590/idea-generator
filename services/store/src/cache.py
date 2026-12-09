"""Redis cache for verdicts and retrieval results.

Verdict keys contain the idea version, profile version, rubric version and
config version, so a profile edit or a rule change can never serve an old
answer. Hits and misses are counted so the dashboard can show them."""
import hashlib
import json
from typing import Any, Dict, Optional

NAMESPACES = ("verdict", "retrieval")


def verdict_key(idea_id: str, idea_version: int, profile_version: int, rubric_version: str, config_version: str) -> str:
    return f"verdict:{idea_id}:v{idea_version}:p{profile_version}:r{rubric_version}:c{config_version}"


def retrieval_key(query: str, filters: Dict[str, Any], kb_version: str) -> str:
    h = hashlib.sha256(json.dumps({"q": query, "f": filters}, sort_keys=True).encode()).hexdigest()[:24]
    return f"retrieval:{h}:kb{kb_version}"


class CacheStore:
    STATS_KEY = "cache:stats"

    def __init__(self, redis, default_ttl: int = 3600):
        self.r = redis
        self.default_ttl = default_ttl

    def get(self, namespace: str, key: str) -> Optional[Any]:
        raw = self.r.get(key)
        self.r.hincrby(self.STATS_KEY, f"{namespace}:{'hits' if raw is not None else 'misses'}", 1)
        return None if raw is None else json.loads(raw)

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        self.r.set(key, json.dumps(value), ex=ttl or self.default_ttl)

    def invalidate_idea(self, idea_id: str) -> int:
        n = 0
        for k in self.r.scan_iter(match=f"verdict:{idea_id}:*"):
            n += self.r.delete(k)
        return n

    def stats(self) -> Dict[str, Dict[str, float]]:
        raw = {k.decode() if isinstance(k, bytes) else k: int(v) for k, v in self.r.hgetall(self.STATS_KEY).items()}
        out = {}
        for ns in NAMESPACES:
            h, m = raw.get(f"{ns}:hits", 0), raw.get(f"{ns}:misses", 0)
            out[ns] = {"hits": h, "misses": m, "hit_rate": round(h / (h + m), 4) if h + m else 0.0}
        return out

    def ping(self) -> bool:
        try:
            return bool(self.r.ping())
        except Exception:
            return False
