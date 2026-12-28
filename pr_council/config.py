import os
from dataclasses import dataclass
from typing import Literal

from google.adk.models.lite_llm import LiteLlm

Provider = Literal["ollama", "gemini"]

# qwen4-abliterated:128k
DEFAULT_OLLAMA_MODEL = "qwen38-abliterated:27b-16k"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"


class ConfigError(ValueError):
    """Raised when runtime model configuration is invalid."""


@dataclass(frozen=True, slots=True)
class ModelSettings:
    provider: Provider = "ollama"
    model: str = DEFAULT_OLLAMA_MODEL
    ollama_think: str = "low"


def load_model_settings() -> ModelSettings:
    raw_provider = os.environ.get("PR_COUNCIL_PROVIDER", "ollama").strip().lower()
    if raw_provider not in ("ollama", "gemini"):
        raise ConfigError(
            f"Unsupported PR_COUNCIL_PROVIDER={raw_provider!r}. Expected 'ollama' or 'gemini'."
        )
    provider: Provider = "ollama" if raw_provider == "ollama" else "gemini"

    default_model = DEFAULT_OLLAMA_MODEL if provider == "ollama" else DEFAULT_GEMINI_MODEL
    model = os.environ.get("PR_COUNCIL_MODEL", default_model).strip()
    if not model:
        raise ConfigError("PR_COUNCIL_MODEL cannot be empty.")

    ollama_think = os.environ.get("PR_COUNCIL_OLLAMA_THINK", "low").strip()
    return ModelSettings(provider=provider, model=model, ollama_think=ollama_think)


def build_model(settings: ModelSettings | None = None) -> LiteLlm | str:
    cfg = settings or load_model_settings()
    if cfg.provider == "gemini":
        return cfg.model

    model_name = cfg.model if cfg.model.startswith("ollama_chat/") else f"ollama_chat/{cfg.model}"
    extra_body = {"think": cfg.ollama_think} if cfg.ollama_think else {}
    return LiteLlm(model=model_name, extra_body=extra_body)