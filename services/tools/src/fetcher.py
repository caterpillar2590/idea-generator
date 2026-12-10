"""The single controlled exit to the internet.

Order for every request: build url -> allow-list -> cache -> robots.txt ->
rate limit -> run budget -> public-IP check -> GET (redirects re-checked,
size capped, retries with back-off) -> content-type check -> sanitise -> cache."""
import ipaddress
import json
import socket
import time
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

import httpx

from .allowlist import AllowList
from .budget import RunBudget
from .cache import MemoryCache, cache_key
from .connectors import CONNECTORS
from .errors import ToolError
from .metrics import Metrics
from .ratelimit import RateLimiter
from .robots import RobotsChecker
from .sanitiser import sanitise_json, sanitise_text

REDIRECTS = {301, 302, 303, 307, 308}


def default_resolver(host: str) -> List[str]:
    try:
        return sorted({str(i[4][0]) for i in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)})
    except socket.gaierror:
        raise ToolError("upstream_error", f"could not resolve {host}", 502)


class Fetcher:
    def __init__(self, cfg: Dict[str, Any], user_agent: str, http: Optional[httpx.Client] = None, cache=None,
                 resolver: Callable[[str], List[str]] = default_resolver, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep, metrics: Optional[Metrics] = None):
        self.cfg, self.ua, self.sleep = cfg, user_agent, sleep
        self.http = http or httpx.Client(follow_redirects=False, timeout=cfg["timeout_seconds"])
        self.cache = cache if cache is not None else MemoryCache(clock)
        self.resolver = resolver
        self.metrics = metrics or Metrics()
        self.allow = AllowList(cfg["domains"])
        rates = {d: {**cfg["default_domain"], **c} for d, c in cfg["domains"].items()}
        self.limiter = RateLimiter(rates, cfg["max_wait_seconds"], clock, sleep)
        self.budget = RunBudget(cfg["run_page_budget"])
        self.robots = RobotsChecker(self._fetch_robots, user_agent, cfg["robots_ttl_seconds"], clock,
                                    self.limiter.set_crawl_delay)

    # ---------- low level HTTP ----------
    def _check_dns(self, host: str) -> None:
        for ip in self.resolver(host):
            if not ipaddress.ip_address(ip).is_global:
                self.metrics.inc("fetch_blocked_total", reason="private_address")
                raise ToolError("blocked_address", f"{host} resolves to a non-public address", 403)

    def _follow(self, url: str, headers: Dict[str, str]) -> SimpleNamespace:
        first_host = urlsplit(url).hostname
        for _ in range(self.cfg["max_redirects"] + 1):
            host, _ = self.allow.check(url)                 # every hop is re-checked
            self._check_dns(host)
            hdrs = dict(headers)
            if host != first_host:
                hdrs.pop("Authorization", None)             # never send tokens to another host
            with self.http.stream("GET", url, headers=hdrs) as r:
                if r.status_code in REDIRECTS and r.headers.get("location"):
                    url = urljoin(url, r.headers["location"])
                    continue
                body, cap = bytearray(), self.cfg["max_response_bytes"]
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > cap:
                        raise ToolError("too_large", f"response is larger than {cap} bytes", 502)
                return SimpleNamespace(status=r.status_code, headers=r.headers, body=bytes(body), url=url)
        raise ToolError("too_many_redirects", "too many redirects", 502)

    def _http_get(self, url: str, headers: Dict[str, str]) -> SimpleNamespace:
        retries, backoff = self.cfg["retries"], self.cfg["backoff_seconds"]
        for attempt in range(retries + 1):
            try:
                resp = self._follow(url, headers)
            except httpx.TimeoutException:
                if attempt < retries:
                    self.metrics.inc("fetch_retries_total")
                    self.sleep(backoff * 2 ** attempt)
                    continue
                raise ToolError("upstream_timeout", "upstream did not answer in time", 504)
            except httpx.TransportError as e:
                if attempt < retries:
                    self.metrics.inc("fetch_retries_total")
                    self.sleep(backoff * 2 ** attempt)
                    continue
                raise ToolError("upstream_error", f"network error: {type(e).__name__}", 502)
            if resp.status in (500, 502, 503, 504) and attempt < retries:
                self.metrics.inc("fetch_retries_total")
                self.sleep(backoff * 2 ** attempt)
                continue
            return resp
        raise AssertionError("unreachable")

    def _fetch_robots(self, url: str):
        _, dom = self.allow.check(url)
        self.limiter.acquire(dom)
        resp = self._http_get(url, {"User-Agent": self.ua})
        return resp.status, resp.body.decode("utf-8", "replace")

    # ---------- public ----------
    def resolve(self, connector: Optional[str], params: Dict[str, Any], url: Optional[str]) -> Tuple[str, Dict[str, str]]:
        if connector:
            if connector not in CONNECTORS:
                raise ToolError("bad_request", f"unknown connector {connector}", 422)
            return CONNECTORS[connector](params)
        if url is None:
            raise ToolError("bad_request", "send exactly one of connector or url", 422)
        return url, {}

    def fetch(self, connector: Optional[str] = None, params: Optional[Dict[str, Any]] = None,
              url: Optional[str] = None, run_id: Optional[str] = None, bypass_cache: bool = False) -> Dict[str, Any]:
        m = self.metrics
        try:
            url, extra_headers = self.resolve(connector, params or {}, url)
            host, dom = self.allow.check(url)
            dom_cfg = {**self.cfg["default_domain"], **self.allow.config_for(dom)}
            key = cache_key(url)

            if not bypass_cache:
                hit = self.cache.get(key)
                if hit is not None:
                    m.inc("fetch_cache_total", result="hit")
                    m.inc("fetch_total", result="ok")
                    return {**hit, "cache_hit": True}
            m.inc("fetch_cache_total", result="miss")

            self.budget.check(run_id)
            if not dom_cfg.get("api"):
                self.robots.check(host, url, dom)
            self.limiter.acquire(dom)
            self.budget.consume(run_id)

            resp = self._http_get(url, {"User-Agent": self.ua, "Accept": "application/json, text/*;q=0.8", **extra_headers})
            if resp.status == 429:
                ra = resp.headers.get("retry-after", "60")
                raise ToolError("rate_limited", "the source is rate limiting us", 429,
                                retry_after=int(ra) if ra.isdigit() else 60)
            if resp.status >= 400:
                raise ToolError("upstream_error", f"source answered {resp.status}", 502, upstream_status=resp.status)

            ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            text = resp.body.decode("utf-8", "replace")
            max_chars = self.cfg["max_chars"]
            if ctype == "application/json" or ctype.endswith("+json"):
                try:
                    content, report = sanitise_json(json.loads(text), max_chars)
                except json.JSONDecodeError:
                    raise ToolError("upstream_error", "source sent invalid JSON", 502)
            elif ctype.startswith("text/") or "xml" in ctype:
                content, report = sanitise_text(text, max_chars)
            else:
                raise ToolError("unsupported_content_type", f"content type {ctype or 'unknown'} is not accepted", 415)

            if report["removed"]:
                m.inc("injections_blocked_total", report["removed"])
                for pid, n in report["patterns"].items():
                    m.inc("injections_blocked_by_pattern_total", n, pattern=pid)
            result = {"url": url, "final_url": resp.url, "status": resp.status, "content_type": ctype,
                      "content": content, "sanitiser": report, "cache_hit": False,
                      "fetched_at": datetime.now(timezone.utc).isoformat()}
            self.cache.set(key, {k: v for k, v in result.items() if k != "cache_hit"}, int(dom_cfg["cache_ttl"]))
            m.inc("fetch_total", result="ok")
            return result
        except ToolError as e:
            m.inc("fetch_total", result=e.code)
            raise
