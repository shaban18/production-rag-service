"""LLM gateway: one call interface with a timeout, retries and model fallback.

Wraps LiteLLM's ``Router``. Models are tried in the configured order: the
first is the primary, the rest are fallbacks used when the primary still
fails after its retries. Any failure is reported as ``LLMError`` so the API
layer can answer with 503 without knowing which provider failed.
"""

import logging

from litellm import Router

from app.config import settings
from app.qa import LLMError

logger = logging.getLogger(__name__)

# Provider prefix -> the setting that holds its API key.
_KEY_SETTINGS = {
    "gemini": "GEMINI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}


def parse_models(raw: str) -> list[str]:
    """Split a comma-separated model list such as ``"gemini/a,gemini/b"``."""
    models = [item.strip() for item in raw.split(",") if item.strip()]
    if not models:
        raise LLMError("LLM_MODELS must list at least one model")
    return models


def build_model_list(models: list[str]) -> list[dict]:
    """Build the Router's model list, attaching the right API key to each model."""
    model_list = []
    for index, model in enumerate(models):
        provider = model.split("/", 1)[0]
        key_setting = _KEY_SETTINGS.get(provider)
        if key_setting is None:
            raise LLMError(f"Unsupported LLM provider '{provider}' in model '{model}'")
        api_key = getattr(settings, key_setting)
        if not api_key:
            raise LLMError(f"{key_setting} is not set (needed for model '{model}')")
        model_list.append(
            {
                "model_name": f"llm-{index}",
                "litellm_params": {"model": model, "api_key": api_key},
            }
        )
    return model_list


class GatewayLLM:
    """Chat-completion client with timeout, retries and fallback models."""

    def __init__(
        self,
        models: list[str] | None = None,
        timeout: float | None = None,
        num_retries: int | None = None,
    ) -> None:
        models = models or parse_models(settings.LLM_MODELS)
        model_list = build_model_list(models)
        names = [entry["model_name"] for entry in model_list]
        self._primary = names[0]
        self._router = Router(
            model_list=model_list,
            fallbacks=[{names[0]: names[1:]}] if len(names) > 1 else [],
            num_retries=settings.LLM_NUM_RETRIES if num_retries is None else num_retries,
            timeout=settings.LLM_TIMEOUT_SECONDS if timeout is None else timeout,
        )

    def generate(self, system: str, prompt: str) -> str:
        """Return the model's text reply, or raise ``LLMError``."""
        try:
            response = self._router.completion(
                model=self._primary,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
            )
        except Exception as exc:  # LiteLLM raises many provider-specific types
            # Log only the exception type: messages can echo request details.
            logger.warning("LLM request failed after retries and fallbacks: %s", type(exc).__name__)
            raise LLMError("The language model request failed") from exc

        text = response.choices[0].message.content
        if not text or not text.strip():
            raise LLMError("The language model returned an empty reply")
        return text