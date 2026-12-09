"""robots.txt checks (RFC 9309 behaviour): 4xx means no rules, so allowed;
5xx or network failure means we cannot know, so disallowed for a short time."""
import time
from typing import Callable, Dict, Optional, Tuple
from urllib.robotparser import RobotFileParser

from .errors import ToolError


class RobotsChecker:
    def __init__(self, fetch_robots: Callable[[str], Tuple[int, str]], user_agent: str, ttl: int = 3600,
                 clock: Callable[[], float] = time.monotonic, on_crawl_delay: Optional[Callable[[str, float], None]] = None):
        self.fetch_robots, self.ua, self.ttl, self.clock = fetch_robots, user_agent, ttl, clock
        self.on_crawl_delay = on_crawl_delay
        self._cache: Dict[str, Tuple[float, Optional[RobotFileParser], bool]] = {}

    def _rules(self, host: str):
        hit = self._cache.get(host)
        if hit and hit[0] > self.clock():
            return hit[1], hit[2]
        try:
            status, body = self.fetch_robots(f"https://{host}/robots.txt")
        except ToolError:
            status, body = 599, ""
        entry: Tuple[float, Optional[RobotFileParser], bool]
        if 200 <= status < 300:
            rp = RobotFileParser()
            rp.parse(body.splitlines())
            entry = (self.clock() + self.ttl, rp, True)
        elif 400 <= status < 500:
            entry = (self.clock() + self.ttl, None, True)            # no robots.txt: everything allowed
        else:
            entry = (self.clock() + 60, None, False)                 # unknown: disallow, retry soon
        self._cache[host] = entry
        return entry[1], entry[2]

    def check(self, host: str, url: str, limiter_key: str) -> None:
        rp, ok = self._rules(host)
        if not ok:
            raise ToolError("robots_disallowed", f"robots.txt for {host} could not be read; not fetching", 403)
        if rp is None:
            return
        if not rp.can_fetch(self.ua, url):
            raise ToolError("robots_disallowed", f"robots.txt for {host} disallows this path", 403)
        delay = rp.crawl_delay(self.ua)
        if delay and self.on_crawl_delay:
            self.on_crawl_delay(limiter_key, float(delay))
