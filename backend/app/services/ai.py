"""
Google Generative AI (Gemini) service wrapper using the new google-genai SDK.
Get a free API key at: https://aistudio.google.com/app/apikey
"""
import asyncio
from typing import Any, Iterable

import structlog

from app.core.config import settings

logger = structlog.get_logger()


def _client():
    from google import genai
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def _build_config(system_prompt: str) -> Any:
    from google.genai import types
    return types.GenerateContentConfig(
        system_instruction=system_prompt,
        max_output_tokens=2048,
        temperature=0.3,
    )


def _candidate_models() -> list[str]:
    ordered = [settings.AI_MODEL, *settings.AI_FALLBACK_MODELS]
    seen: set[str] = set()
    models: list[str] = []
    for model in ordered:
        if model and model not in seen:
            seen.add(model)
            models.append(model)
    return models


def _is_transient_model_error(exc: Exception) -> bool:
    text = str(exc).upper()
    return any(token in text for token in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED"))


def _contents_from_messages(messages: list[dict[str, str]]) -> list[Any]:
    """Convert [{role, content}] to google-genai Content objects."""
    from google.genai import types
    result = []
    for msg in messages:
        role = "model" if msg["role"] == "assistant" else "user"
        result.append(types.Content(role=role, parts=[types.Part(text=msg["content"])]))
    return result


def _generate_text(client: Any, config: Any, contents: Iterable[Any]) -> tuple[str, str]:
    last_exc: Exception | None = None
    models = _candidate_models()
    contents_list = list(contents)

    for index, model in enumerate(models):
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents_list,
                config=config,
            )
            if not response.text:
                raise ValueError(f"Empty response from model {model}")
            return response.text, model
        except Exception as exc:
            last_exc = exc
            is_retryable = _is_transient_model_error(exc)
            if is_retryable and index < len(models) - 1:
                logger.warning(
                    "gemini_fallback",
                    failed_model=model,
                    fallback_model=models[index + 1],
                    error=str(exc),
                )
                continue
            logger.error("gemini_error", model=model, error=str(exc))
            raise

    raise RuntimeError("No Gemini models configured") from last_exc


async def chat_async(system_prompt: str, messages: list[dict[str, str]]) -> str:
    """Async Gemini call for FastAPI endpoints."""
    text, _ = await chat_async_with_model(system_prompt, messages)
    return text


async def chat_async_with_model(system_prompt: str, messages: list[dict[str, str]]) -> tuple[str, str]:
    """Async Gemini call that also returns the model that produced the response."""
    client = _client()
    config = _build_config(system_prompt)
    contents = _contents_from_messages(messages)
    return await asyncio.to_thread(_generate_text, client, config, contents)


def chat_sync(system_prompt: str, messages: list[dict[str, str]]) -> str:
    """Synchronous version for Celery tasks."""
    text, _ = chat_sync_with_model(system_prompt, messages)
    return text


def chat_sync_with_model(system_prompt: str, messages: list[dict[str, str]]) -> tuple[str, str]:
    """Synchronous version for Celery tasks that returns the model used."""
    client = _client()
    config = _build_config(system_prompt)
    contents = _contents_from_messages(messages)
    return _generate_text(client, config, contents)
