"""Bounded synchronous HTTP operations shared by the worker's providers."""

from collections.abc import Callable
import time
import httpx
from groundwork.errors import ProviderError, ResearchCancelled


def post_json(client: httpx.Client, url: str, *, headers: dict, payload: dict,
              provider: str, retries: int, cancelled: Callable[[], bool],
              on_attempt: Callable[[], None]) -> dict:
    """Retry transient statuses only; never expose bodies, keys or request URLs."""
    for attempt in range(retries + 1):
        if cancelled():
            raise ResearchCancelled("Research cancelled.")
        on_attempt()
        try:
            response = client.post(url, headers=headers, json=payload)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt == retries:
                raise ProviderError(f"{provider} could not be reached. Check connectivity and retry.") from exc
            _wait(attempt, cancelled)
            continue
        if cancelled():
            raise ResearchCancelled("Research cancelled.")
        if response.status_code in {408, 429, 500, 502, 503, 504, 529}:
            if attempt < retries:
                _wait(attempt, cancelled)
                continue
            if response.status_code == 429:
                raise ProviderError(f"{provider} rate limit or quota reached. Check your account quota and retry later.")
            raise ProviderError(f"{provider} is temporarily unavailable. Retry later.")
        if response.status_code in {401, 403}:
            raise ProviderError(f"{provider} rejected the server credentials. Check its API key and account permissions.")
        if response.status_code == 404:
            raise ProviderError(f"{provider} model or endpoint was not found. Check the configured model name.")
        if response.status_code >= 400:
            raise ProviderError(f"{provider} rejected the request (HTTP {response.status_code}). Check the configured model and API settings.")
        if response.is_redirect:
            raise ProviderError(f"{provider} returned an unexpected redirect.")
        try:
            result = response.json()
        except ValueError as exc:
            raise ProviderError(f"{provider} returned an invalid JSON response.") from exc
        if not isinstance(result, dict):
            raise ProviderError(f"{provider} returned an unexpected response shape.")
        return result
    raise ProviderError(f"{provider} request failed.")


def _wait(attempt: int, cancelled: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 0.25 * (2 ** attempt)
    while time.monotonic() < deadline:
        if cancelled():
            raise ResearchCancelled("Research cancelled.")
        time.sleep(min(0.05, max(0, deadline - time.monotonic())))
