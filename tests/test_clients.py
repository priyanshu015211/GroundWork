"""Offline provider-contract and failure-path tests. No paid API calls."""

import json
import httpx
import pytest

from groundwork.clients.llm import LLMClient
from groundwork.clients.search import SearchClient, canonicalize_url
from groundwork.config import Settings
from groundwork.errors import ProviderError


def settings(**kwargs):
    return Settings(gemini_api_key="gemini-test-secret", anthropic_api_key="anthropic-test-secret",
                    tavily_api_key="tavily-test-secret", max_provider_retries=0, **kwargs)


def test_gemini_json_contract_and_usage_accounting():
    requests = []
    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"ok":true}'}]}}],
                                         "usageMetadata": {"promptTokenCount": 17, "candidatesTokenCount": 9, "thoughtsTokenCount": 3}})
    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = LLMClient(settings(), client=http)
        assert client.generate_json("Return ok") == {"ok": True}
        assert (client.calls, client.input_tokens, client.output_tokens) == (1, 17, 12)
    request = requests[0]
    assert request.headers["x-goog-api-key"] == "gemini-test-secret"
    assert "secret" not in str(request.url)
    assert json.loads(request.content)["generationConfig"]["responseMimeType"] == "application/json"
    assert "temperature" not in json.loads(request.content)["generationConfig"]
    assert json.loads(request.content)["generationConfig"]["thinkingConfig"]["thinkingLevel"] == "LOW"


def test_anthropic_contract_and_structured_output():
    requests = []
    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"content": [{"type": "text", "text": '```json\n{"ok":true}\n```'}],
                                         "stop_reason": "end_turn", "usage": {"input_tokens": 8, "output_tokens": 4}})
    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = LLMClient(settings(), provider="anthropic", client=http)
        assert client.generate_json("Return ok") == {"ok": True}
        assert client.input_tokens == 8
    assert requests[0].url.path == "/v1/messages"
    assert requests[0].headers["x-api-key"] == "anthropic-test-secret"
    assert requests[0].headers["anthropic-version"] == "2026-10-21"
    payload = json.loads(requests[0].content)
    assert "temperature" not in payload
    assert payload["output_config"]["effort"] == "low"


def test_provider_rejection_never_echoes_secret_body():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, json={"error": "gemini-test-secret"}))) as http:
        client = LLMClient(settings(), client=http)
        with pytest.raises(ProviderError) as caught:
            client.generate("Research")
        assert "secret" not in str(caught.value)
        assert "credentials" in caught.value.public_message
        assert client.calls == 1


def test_transient_retries_are_bounded_and_counted(monkeypatch):
    from groundwork.clients import transport
    monkeypatch.setattr(transport, "_wait", lambda *args: None)
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429))) as http:
        cfg = Settings(gemini_api_key="test", max_provider_retries=2)
        client = LLMClient(cfg, client=http)
        with pytest.raises(ProviderError, match="quota"):
            client.generate("Research")
        assert client.calls == 3


@pytest.mark.parametrize("payload", [
    {"candidates": []},
    {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "cut off"}]}}]},
    {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "not JSON"}]}}]},
])
def test_unusable_generation_is_not_a_success(payload):
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))) as http:
        with pytest.raises(ProviderError):
            LLMClient(settings(), client=http).generate_json("Research")


def test_search_retrieves_text_and_deduplicates_tracking_urls():
    requests = []
    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"results": [
            {"title": "Source", "url": "https://example.com/doc?utm_source=x#intro", "content": "snippet", "raw_content": "Full source text."},
            {"title": "Duplicate", "url": "https://example.com/doc", "content": "duplicate"},
            {"title": "Unsafe", "url": "http://127.0.0.1/admin", "content": "local"},
        ]})
    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = SearchClient(settings(), client=http)
        sources = client.search("research question", max_results=3)
        assert len(sources) == 1
        assert sources[0].content == "Full source text."
        assert sources[0].url == "https://example.com/doc"
        assert client.calls == 1
    assert json.loads(requests[0].content)["include_raw_content"] == "text"


@pytest.mark.parametrize("url", ["javascript:alert(1)", "http://localhost/private", "https://user:secret@example.com", "https://example.com/<script>", "http://169.254.169.254/latest"])
def test_unsafe_links_rejected(url):
    assert canonicalize_url(url) is None
