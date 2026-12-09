from src.robots import RobotsChecker
from src.errors import ToolError
import pytest

UA = "TestBot/1.0"
H = "site.com"


def checker(status, body="", delay_cb=None, clock=lambda: 0.0, calls=None):
    def fetch(url):
        if calls is not None:
            calls.append(url)
        if isinstance(status, Exception):
            raise status
        return status, body
    return RobotsChecker(fetch, UA, 3600, clock, delay_cb)


def test_disallowed_path_blocked_allowed_path_ok():
    c = checker(200, "User-agent: *\nDisallow: /private/\n")
    c.check(H, "https://site.com/public", "k")
    with pytest.raises(ToolError) as e:
        c.check(H, "https://site.com/private/x", "k")
    assert e.value.code == "robots_disallowed"


def test_specific_agent_rules_win():
    c = checker(200, "User-agent: *\nAllow: /\n\nUser-agent: TestBot\nDisallow: /\n")
    with pytest.raises(ToolError):
        c.check(H, "https://site.com/a", "k")


def test_404_means_allowed():
    checker(404).check(H, "https://site.com/anything", "k")


def test_5xx_means_not_allowed():
    with pytest.raises(ToolError):
        checker(503).check(H, "https://site.com/a", "k")


def test_unreachable_robots_means_not_allowed():
    with pytest.raises(ToolError):
        checker(ToolError("upstream_error", "x", 502)).check(H, "https://site.com/a", "k")


def test_rules_are_cached_until_ttl():
    calls, now = [], [0.0]
    c = checker(200, "User-agent: *\nAllow: /\n", clock=lambda: now[0], calls=calls)
    c.check(H, "https://site.com/a", "k"), c.check(H, "https://site.com/b", "k")
    assert len(calls) == 1
    now[0] = 4000
    c.check(H, "https://site.com/a", "k")
    assert len(calls) == 2


def test_failure_is_retried_soon_not_after_an_hour():
    calls, now = [], [0.0]
    c = checker(500, clock=lambda: now[0], calls=calls)
    for _ in range(2):
        with pytest.raises(ToolError):
            c.check(H, "https://site.com/a", "k")
    assert len(calls) == 1
    now[0] = 61
    with pytest.raises(ToolError):
        c.check(H, "https://site.com/a", "k")
    assert len(calls) == 2


def test_crawl_delay_is_forwarded():
    seen = []
    c = checker(200, "User-agent: *\nCrawl-delay: 7\n", delay_cb=lambda k, d: seen.append((k, d)))
    c.check(H, "https://site.com/a", "site")
    assert seen == [("site", 7.0)]
