"""Tavily retrieval with source content, bounded retries and URL deduplication."""

from collections.abc import Callable
import ipaddress
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import httpx
from groundwork.clients.transport import post_json
from groundwork.config import Settings
from groundwork.models import Source
from groundwork.errors import ProviderError


def canonicalize_url(value: str) -> str | None:
    """Canonicalize public HTTP(S) links; never expose executable or local links."""
    if not isinstance(value, str) or len(value) > 2048:
        return None
    try:
        parts = urlsplit(value.strip())
        host = (parts.hostname or "").lower()
        if parts.scheme.lower() not in {"http", "https"} or not host or parts.username or parts.password:
            return None
        if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value) or any(ch in value for ch in '\\<>"'):
            return None
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            if "." not in host:
                return None
        port = parts.port
        netloc = f"[{host}]" if ":" in host else host
        if port and not ((parts.scheme == "http" and port == 80) or (parts.scheme == "https" and port == 443)):
            netloc += f":{port}"
        query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                           if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}])
        return urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", query, ""))
    except (ValueError, UnicodeError):
        return None


class SearchClient:
    def __init__(self, settings: Settings, *, client: httpx.Client | None = None,
                 cancelled: Callable[[], bool] = lambda: False) -> None:
        if not settings.tavily_api_key:
            raise ValueError("Tavily API key is required.")
        self.settings = settings
        self.cancelled = cancelled
        self.calls = 0
        self._owned_client = client is None
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(settings.request_timeout_seconds, connect=min(10.0, settings.request_timeout_seconds)),
            follow_redirects=False,
        )

    def close(self) -> None:
        if self._owned_client:
            self._client.close()

    def _attempt(self) -> None:
        self.calls += 1

    def search(self, query: str, *, max_results: int = 3) -> list[Source]:
        if not query.strip():
            raise ValueError("query cannot be empty.")
        if not 1 <= max_results <= 12:
            raise ValueError("max_results must be between 1 and 12.")
        response = post_json(
            self._client, "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {self.settings.tavily_api_key}"},
            payload={"query": query[:400], "max_results": max_results, "search_depth": "basic",
                     "include_raw_content": "text", "include_answer": False, "auto_parameters": False},
            provider="Tavily", retries=self.settings.max_provider_retries,
            cancelled=self.cancelled, on_attempt=self._attempt,
        )
        result = []
        seen = set()
        items = response.get("results", [])
        if not isinstance(items, list):
            raise ProviderError("Tavily returned an unexpected search result shape.")
        for item in items[:max_results]:
            if not isinstance(item, dict):
                continue
            url = canonicalize_url(item.get("url"))
            if not url or url in seen:
                continue
            raw = item.get("raw_content")
            snippet = item.get("content")
            content = raw if isinstance(raw, str) and raw.strip() else snippet if isinstance(snippet, str) else ""
            if not content.strip():
                continue
            title = item.get("title") if isinstance(item.get("title"), str) else ""
            result.append(Source(url=url, title=title.strip()[:300] or urlsplit(url).hostname or "Source",
                                 snippet=(snippet if isinstance(snippet, str) else content)[:600],
                                 content=content[:12_000], source_type="web" if isinstance(raw, str) and raw.strip() else "search-excerpt"))
            seen.add(url)
        return result
