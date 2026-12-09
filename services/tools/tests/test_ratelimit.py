import pytest

from src.errors import ToolError
from src.ratelimit import RateLimiter
from .conftest import FakeClock


def make(rate=1, burst=2, max_wait=5):
    c = FakeClock()
    return RateLimiter({"a.com": {"rate_per_sec": rate, "burst": burst}, "b.com": {"rate_per_sec": rate, "burst": burst}},
                       max_wait, c.now, c.sleep), c


def test_burst_is_free_then_waits():
    rl, c = make()
    assert rl.acquire("a.com") == 0 and rl.acquire("a.com") == 0
    assert rl.acquire("a.com") == pytest.approx(1.0) and c.sleeps == [pytest.approx(1.0)]


def test_refills_over_time():
    rl, c = make()
    rl.acquire("a.com"), rl.acquire("a.com")
    c.t += 2
    assert rl.acquire("a.com") == 0


def test_over_max_wait_returns_429_with_retry_after():
    rl, _ = make(rate=0.1, burst=1, max_wait=2)
    rl.acquire("a.com")
    with pytest.raises(ToolError) as e:
        rl.acquire("a.com")
    assert e.value.status == 429 and e.value.extra["retry_after"] == 10


def test_domains_are_independent():
    rl, _ = make(burst=1)
    rl.acquire("a.com")
    assert rl.acquire("b.com") == 0


def test_crawl_delay_only_slows_down():
    rl, c = make(rate=5, burst=1)
    rl.set_crawl_delay("a.com", 2)        # 0.5 req/s, slower than 5/s
    rl.acquire("a.com")
    assert rl.acquire("a.com") == pytest.approx(2.0)
    rl2, _ = make(rate=0.1, burst=1)
    rl2.set_crawl_delay("a.com", 1)       # would be 1/s, faster: ignored
    assert rl2.rates["a.com"]["rate"] == 0.1
