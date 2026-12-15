import pytest

from groundwork.config import ConfigurationError, Settings


def test_config_can_load_without_keys_for_local_bootstrap(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    settings = Settings.from_env(require_api_keys=False)
    assert settings.max_research_rounds == 3


@pytest.mark.parametrize(
    ("provider", "missing_key"),
    [("gemini", "GEMINI_API_KEY"), ("anthropic", "ANTHROPIC_API_KEY")],
)
def test_config_requires_keys_for_live_clients(monkeypatch, provider, missing_key):
    monkeypatch.setenv("GROUNDWORK_PROVIDER", provider)
    # Empty values cannot be replaced by a key from a developer's local .env.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("TAVILY_API_KEY", "test")
    with pytest.raises(ConfigurationError, match=missing_key):
        Settings.from_env(require_api_keys=True)
