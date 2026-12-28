import pytest
from google.adk.models.lite_llm import LiteLlm

from pr_council.config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OLLAMA_MODEL,
    ConfigError,
    build_model,
    load_model_settings,
)


def test_default_ollama_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PR_COUNCIL_PROVIDER", raising=False)
    monkeypatch.delenv("PR_COUNCIL_MODEL", raising=False)
    monkeypatch.delenv("PR_COUNCIL_OLLAMA_THINK", raising=False)

    model = build_model()
    assert isinstance(model, LiteLlm)
    assert model.model == f"ollama_chat/{DEFAULT_OLLAMA_MODEL}"


def test_gemini_provider_returns_model_string(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PR_COUNCIL_PROVIDER", "gemini")
    monkeypatch.delenv("PR_COUNCIL_MODEL", raising=False)

    model = build_model()
    assert model == DEFAULT_GEMINI_MODEL


def test_custom_ollama_model_does_not_double_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PR_COUNCIL_PROVIDER", "ollama")
    monkeypatch.setenv("PR_COUNCIL_MODEL", "ollama_chat/qwen3:14b")

    model = build_model()
    assert isinstance(model, LiteLlm)
    assert model.model == "ollama_chat/qwen3:14b"


def test_invalid_provider_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PR_COUNCIL_PROVIDER", "openai")
    with pytest.raises(ConfigError):
        load_model_settings()