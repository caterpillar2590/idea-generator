import json as jsonlib
from pathlib import Path

import httpx
import pytest

from src.fetcher import Fetcher

CFG_PATH = Path(__file__).resolve().parents[3] / "config" / "tools.json"
HN = "https://hacker-news.firebaseio.com/v0"
PUBLIC_IP = ["93.184.216.34"]


class FakeClock:
    def __init__(self):
        self.t, self.sleeps = 1000.0, []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


class Net:
    """A fake internet. Records every request that actually leaves the tool layer."""

    def __init__(self):
        self.routes, self.calls, self.headers = {}, [], []

    def add(self, url, status=200, json=None, text=None, headers=None, sequence=None):
        h = dict(headers or {})
        if json is not None:
            h.setdefault("content-type", "application/json")
        elif text is not None:
            h.setdefault("content-type", "text/html")
        self.routes[url] = {"status": status, "json": json, "text": text, "headers": h, "seq": list(sequence or [])}
        return self

    def handler(self, request: httpx.Request):
        url = str(request.url)
        self.calls.append(url)
        self.headers.append(dict(request.headers))
        r = self.routes.get(url)
        if r is None:
            return httpx.Response(404, text="not found", headers={"content-type": "text/plain"})
        if r["seq"]:
            nxt = r["seq"].pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return httpx.Response(nxt, text="x", headers={"content-type": "text/plain"})
        if r["json"] is not None:
            return httpx.Response(r["status"], content=jsonlib.dumps(r["json"]), headers=r["headers"])
        return httpx.Response(r["status"], content=(r["text"] or "").encode(), headers=r["headers"])

    def count(self, url):
        return self.calls.count(url)


@pytest.fixture()
def cfg():
    c = jsonlib.loads(CFG_PATH.read_text())
    c["domains"]["www.example-site.com"] = {"rate_per_sec": 10, "burst": 10, "cache_ttl": 600, "api": False}
    return c


@pytest.fixture()
def clock():
    return FakeClock()


@pytest.fixture()
def net():
    return Net()


@pytest.fixture()
def make(cfg, clock, net):
    def _make(config=None, resolver=None, **kw):
        http = httpx.Client(transport=httpx.MockTransport(net.handler), follow_redirects=False)
        return Fetcher(config or cfg, "TestBot/1.0 (+test)", http=http, resolver=resolver or (lambda h: PUBLIC_IP),
                       clock=clock.now, sleep=clock.sleep, **kw)
    return _make


@pytest.fixture()
def fetcher(make, net):
    net.add("https://www.example-site.com/robots.txt", status=404)
    return make()
