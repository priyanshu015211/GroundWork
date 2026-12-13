"""Environment configuration. Provider secrets never belong in a browser bundle."""

from dataclasses import dataclass
import os
import re
from dotenv import load_dotenv


class ConfigurationError(ValueError):
    """An actionable, non-secret configuration error."""


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str = ""
    tavily_api_key: str = ""
    model: str = "claude-sonnet-5-5"
    max_research_rounds: int = 3
    max_revisions: int = 1
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    anthropic_model: str = "claude-sonnet-5-5"
    provider: str = "gemini"
    request_timeout_seconds: float = 45.0
    max_provider_retries: int = 2
    demo_step_delay: float = 0.12
    anthropic_api_version: str = "2026-10-21"

    @classmethod
    def from_env(cls, *, require_api_keys: bool = True) -> "Settings":
        load_dotenv(override=False)
        anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        tavily_key = os.getenv("TAVILY_API_KEY", "").strip()
        provider = os.getenv("GROUNDWORK_PROVIDER", "gemini").strip().lower()
        if provider not in {"gemini", "anthropic"}:
            raise ConfigurationError("GROUNDWORK_PROVIDER must be gemini or anthropic.")
        anthropic_model = os.getenv("ANTHROPIC_MODEL", os.getenv("GROUNDWORK_MODEL", "claude-sonnet-5-5")).strip()
        gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
        for name, value in [("ANTHROPIC_MODEL", anthropic_model), ("GEMINI_MODEL", gemini_model)]:
            if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", value):
                raise ConfigurationError(f"{name} must be a model identifier without spaces or URL paths.")
        version = os.getenv("ANTHROPIC_API_VERSION", "2026-10-21").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", version):
            raise ConfigurationError("ANTHROPIC_API_VERSION must have YYYY-MM-DD format.")
        settings = cls(
            anthropic_api_key=anthropic_key, tavily_api_key=tavily_key,
            gemini_api_key=gemini_key, model=anthropic_model,
            anthropic_model=anthropic_model, gemini_model=gemini_model, provider=provider,
            max_research_rounds=_integer("MAX_RESEARCH_ROUNDS", 3, 1, 3),
            max_revisions=_integer("MAX_REVISIONS", 1, 0, 2),
            request_timeout_seconds=_number("GROUNDWORK_REQUEST_TIMEOUT", 45.0, 1.0, 120.0),
            max_provider_retries=_integer("GROUNDWORK_PROVIDER_RETRIES", 2, 0, 3),
            demo_step_delay=_number("GROUNDWORK_DEMO_STEP_DELAY", 0.12, 0.0, 0.15),
            anthropic_api_version=version,
        )
        if require_api_keys:
            settings.require_live(provider)
        return settings

    def require_live(self, provider: str) -> None:
        if provider not in {"gemini", "anthropic"}:
            raise ConfigurationError("Select Gemini or Anthropic for live research.")
        key = self.gemini_api_key if provider == "gemini" else self.anthropic_api_key
        if not key:
            raise ConfigurationError(f"{provider.upper()}_API_KEY is not set on the server.")
        if not self.tavily_api_key:
            raise ConfigurationError("TAVILY_API_KEY is not set on the server.")


def _integer(name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(os.getenv(name, str(default)).strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer.") from exc
    if not low <= value <= high:
        raise ConfigurationError(f"{name} must be between {low} and {high}.")
    return value


def _number(name: str, default: float, low: float, high: float) -> float:
    try:
        value = float(os.getenv(name, str(default)).strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a number.") from exc
    if not low <= value <= high:
        raise ConfigurationError(f"{name} must be between {low} and {high}.")
    return value
