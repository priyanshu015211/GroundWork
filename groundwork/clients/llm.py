"""Gemini and Anthropic adapters using the documented HTTP APIs."""

from collections.abc import Callable
import json
import re
import httpx
from groundwork.clients.transport import post_json
from groundwork.config import Settings
from groundwork.errors import ProviderError


class LLMClient:
    def __init__(self, settings: Settings, *, provider: str | None = None,
                 client: httpx.Client | None = None,
                 cancelled: Callable[[], bool] = lambda: False) -> None:
        self.provider = provider or settings.provider
        if self.provider not in {"gemini", "anthropic"}:
            raise ValueError("LLM provider must be gemini or anthropic.")
        self.key = settings.gemini_api_key if self.provider == "gemini" else settings.anthropic_api_key
        if not self.key:
            raise ValueError(f"{self.provider.title()} API key is required.")
        self.model = settings.gemini_model if self.provider == "gemini" else settings.anthropic_model
        self.settings = settings
        self._owned_client = client is None
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(settings.request_timeout_seconds, connect=min(10.0, settings.request_timeout_seconds)),
            follow_redirects=False,
        )
        self.cancelled = cancelled
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def close(self) -> None:
        if self._owned_client:
            self._client.close()

    def _attempt(self) -> None:
        self.calls += 1

    def generate(self, prompt: str, *, system: str | None = None,
                 max_tokens: int = 3000, json_mode: bool = False) -> str:
        if not prompt.strip():
            raise ValueError("prompt cannot be empty.")
        if len(prompt) > 160_000:
            raise ValueError("Prompt exceeded the bounded context budget.")
        instruction = system or "Return an accurate answer. Clearly identify uncertainty."
        if self.provider == "gemini":
            payload = {
                "systemInstruction": {"parts": [{"text": instruction}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": max_tokens},
            }
            if re.match(r"gemini-[34](?:[.-]|$)", self.model):
                payload["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "LOW"}
            if json_mode:
                payload["generationConfig"]["responseMimeType"] = "application/json"
            response = post_json(
                self._client, f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self.key}, payload=payload, provider="Gemini",
                retries=self.settings.max_provider_retries, cancelled=self.cancelled, on_attempt=self._attempt,
            )
            usage = response.get("usageMetadata") or {}
            self.input_tokens += _count(usage.get("promptTokenCount"))
            self.output_tokens += _count(usage.get("candidatesTokenCount")) + _count(usage.get("thoughtsTokenCount"))
            candidates = response.get("candidates") or []
            if not candidates:
                raise ProviderError("Gemini returned no answer. The request may have been blocked by the provider.")
            candidate = candidates[0]
            if candidate.get("finishReason") not in (None, "STOP"):
                raise ProviderError("Gemini did not finish a usable answer. Try a narrower topic or a model with a larger output budget.")
            parts = (candidate.get("content") or {}).get("parts") or []
            text = "".join(part.get("text", "") for part in parts if isinstance(part, dict) and not part.get("thought"))
        else:
            payload = {"model": self.model, "max_tokens": max_tokens,
                       "system": instruction, "messages": [{"role": "user", "content": prompt}]}
            if self.model.startswith(("claude-sonnet-5", "claude-opus-5", "claude-fable-5", "claude-mythos-5")):
                payload["output_config"] = {"effort": "low"}
            response = post_json(
                self._client, "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": self.key, "anthropic-version": self.settings.anthropic_api_version},
                payload=payload,
                provider="Anthropic", retries=self.settings.max_provider_retries,
                cancelled=self.cancelled, on_attempt=self._attempt,
            )
            usage = response.get("usage") or {}
            self.input_tokens += _count(usage.get("input_tokens"))
            self.output_tokens += _count(usage.get("output_tokens"))
            if response.get("stop_reason") not in (None, "end_turn", "stop_sequence"):
                raise ProviderError("Anthropic did not finish a usable answer. Try a narrower topic or a larger output budget.")
            text = "".join(block.get("text", "") for block in response.get("content", [])
                           if isinstance(block, dict) and block.get("type") == "text")
        if not text.strip():
            raise ProviderError(f"{self.provider.title()} returned an empty answer.")
        return text.strip()

    def generate_json(self, prompt: str, *, system: str | None = None, max_tokens: int = 4000) -> dict:
        value = self.generate(
            prompt, system=(system or "") + "\nReturn exactly one JSON object, without commentary or markdown fences.",
            max_tokens=max_tokens, json_mode=True,
        )
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", value, flags=re.DOTALL)
        if fenced:
            value = fenced.group(1)
        try:
            parsed = json.loads(value)
        except (ValueError, TypeError) as exc:
            raise ProviderError(f"{self.provider.title()} returned malformed structured output. Retry the research run.") from exc
        if not isinstance(parsed, dict):
            raise ProviderError(f"{self.provider.title()} returned an unexpected structured output shape.")
        return parsed


def _count(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0
