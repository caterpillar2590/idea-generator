"""Connectors build official-API URLs from strictly validated parameters, so a
scout can never smuggle a path or a host through `params`."""
import os
import re
from typing import Any, Dict, Tuple
from urllib.parse import quote, urlencode

from .errors import ToolError

HN_ENDPOINTS = {"topstories", "newstories", "beststories", "askstories", "showstories", "jobstories", "maxitem"}
_SUBREDDIT = re.compile(r"^[A-Za-z0-9_]{2,21}$")
_GH_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


def _bad(msg: str):
    raise ToolError("bad_request", msg, 422)


def hackernews(params: Dict[str, Any]) -> Tuple[str, Dict[str, str]]:
    base = "https://hacker-news.firebaseio.com/v0"
    if "item" in params:
        try:
            item = int(params["item"])
        except (TypeError, ValueError):
            _bad("item must be an integer")
        if item < 1:
            _bad("item must be positive")
        return f"{base}/item/{item}.json", {}
    ep = params.get("endpoint")
    if ep not in HN_ENDPOINTS:
        _bad(f"endpoint must be one of {sorted(HN_ENDPOINTS)} or pass item")
    return f"{base}/{ep}.json", {}


def github(params: Dict[str, Any]) -> Tuple[str, Dict[str, str]]:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    if "repo" in params:
        owner, _, name = str(params["repo"]).partition("/")
        if not (_GH_NAME.match(owner) and _GH_NAME.match(name)) or owner in (".", "..") or name in (".", ".."):
            _bad("repo must look like owner/name")
        return f"https://api.github.com/repos/{quote(owner)}/{quote(name)}", headers
    q = params.get("q")
    if not isinstance(q, str) or not 1 <= len(q) <= 256:
        _bad("q (search query, 1-256 chars) or repo is required")
    sort = params.get("sort", "stars")
    if sort not in ("stars", "updated", "help-wanted-issues"):
        _bad("sort must be stars, updated or help-wanted-issues")
    per_page = int(params.get("per_page", 30))
    page = int(params.get("page", 1))
    if not 1 <= per_page <= 100 or not 1 <= page <= 10:
        _bad("per_page must be 1-100 and page 1-10")
    qs = urlencode({"q": q, "sort": sort, "order": "desc", "per_page": per_page, "page": page})
    return f"https://api.github.com/search/repositories?{qs}", headers


def reddit(params: Dict[str, Any]) -> Tuple[str, Dict[str, str]]:
    token = os.environ.get("REDDIT_TOKEN")
    if not token:
        raise ToolError("not_configured", "REDDIT_TOKEN is not set", 503)
    sub = params.get("subreddit", "")
    if not isinstance(sub, str) or not _SUBREDDIT.match(sub):
        _bad("subreddit must be 2-21 letters, digits or underscores")
    listing = params.get("listing", "new")
    if listing not in ("new", "hot", "top"):
        _bad("listing must be new, hot or top")
    limit = int(params.get("limit", 25))
    if not 1 <= limit <= 100:
        _bad("limit must be 1-100")
    return f"https://oauth.reddit.com/r/{sub}/{listing}?limit={limit}", {"Authorization": f"Bearer {token}"}


CONNECTORS = {"hackernews": hackernews, "github": github, "reddit": reddit}
