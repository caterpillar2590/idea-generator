import pytest

from src.allowlist import AllowList
from src.errors import ToolError

AL = AllowList({"api.github.com": {}, "hacker-news.firebaseio.com": {}})


def test_exact_and_subdomain_allowed():
    assert AL.check("https://api.github.com/x") == ("api.github.com", "api.github.com")
    assert AL.check("https://v2.api.github.com/x")[1] == "api.github.com"


@pytest.mark.parametrize("url", [
    "http://api.github.com/x",                       # not https
    "https://api.github.com.evil.com/x",             # lookalike suffix
    "https://evilapi.github.com.attacker.io/",       # lookalike
    "https://notapi.github.com@evil.com/",           # credentials trick
    "https://user:pw@api.github.com/x",              # credentials
    "https://api.github.com:8443/x",                 # odd port
    "https://127.0.0.1/x", "https://[::1]/x", "https://169.254.169.254/latest/meta-data",
    "https://example.com/",                          # not listed
    "ftp://api.github.com/x", "file:///etc/passwd",
])
def test_rejected(url):
    with pytest.raises(ToolError) as e:
        AL.check(url)
    assert e.value.status in (403, 422)


def test_host_that_only_ends_with_the_name_is_rejected():
    with pytest.raises(ToolError):
        AL.check("https://notapi.github.com.example/")
    with pytest.raises(ToolError):
        AL.check("https://xapi.github.com.evil/")


def test_case_and_trailing_dot_normalised():
    assert AL.check("https://API.GitHub.com./x")[1] == "api.github.com"


def test_malformed_url():
    with pytest.raises(ToolError) as e:
        AL.check("https://api.github.com:notaport/")
    assert e.value.code == "bad_request"
