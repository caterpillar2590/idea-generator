"""Domain allow-list. Only https, only port 443, only hosts that equal or are
subdomains of an allowed domain. Lookalikes (api.github.com.evil.com) fail."""
import ipaddress
from typing import Dict, Tuple
from urllib.parse import urlsplit

from .errors import ToolError


class AllowList:
    def __init__(self, domains: Dict[str, dict]):
        self.domains = {d.lower(): cfg for d, cfg in domains.items()}

    def check(self, url: str) -> Tuple[str, str]:
        """Returns (host, matched_allow_list_domain) or raises ToolError."""
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            raise ToolError("bad_request", "malformed url", 422)
        if parts.scheme != "https":
            raise ToolError("domain_not_allowed", "only https urls are allowed", 403)
        if parts.username or parts.password:
            raise ToolError("domain_not_allowed", "credentials in url are not allowed", 403)
        if port not in (None, 443):
            raise ToolError("domain_not_allowed", "only port 443 is allowed", 403)
        host = (parts.hostname or "").lower().rstrip(".")
        if not host:
            raise ToolError("bad_request", "url has no host", 422)
        try:
            ipaddress.ip_address(host)
            raise ToolError("domain_not_allowed", "ip addresses are not allowed", 403)
        except ValueError:
            pass
        for d in self.domains:
            if host == d or host.endswith("." + d):
                return host, d
        raise ToolError("domain_not_allowed", f"{host} is not on the allow-list", 403)

    def config_for(self, domain: str) -> dict:
        return self.domains[domain]
