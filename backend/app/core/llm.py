"""
LLM priority-chain wrapper.

Tries each provider in LLM_PROVIDERS order.
On rate-limit / quota errors it moves to the next provider automatically.
All other errors (bad auth, malformed request) are re-raised immediately.

Configure via .env:
    LLM_PROVIDERS=openai/gpt-4o,anthropic/claude-3-5-sonnet-20241022,ollama/llama3
"""
from __future__ import annotations

import asyncio
from typing import AsyncGenerator, Any
import structlog

import litellm
from litellm import acompletion

from app.core.config import get_settings

log = structlog.get_logger()
litellm.set_verbose = False


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _litellm_model_name(provider: str, model: str) -> str:
    """Convert our provider/model format to a LiteLLM model string."""
    if provider == "openai":
        return model                           # e.g. "gpt-4o"
    if provider == "anthropic":
        return model                           # e.g. "claude-3-5-sonnet-20241022"
    if provider == "azure":
        return f"azure/{model}"               # e.g. "azure/my-deployment"
    if provider == "ollama":
        return f"ollama/{model}"              # e.g. "ollama/llama3"
    if provider == "groq":
        return f"groq/{model}"               # e.g. "groq/llama3-8b-8192"
    if provider == "cohere":
        return f"cohere/{model}"
    return model


def _extra_kwargs(provider: str) -> dict[str, Any]:
    """Extra kwargs required by specific providers."""
    settings = get_settings()
    kwargs: dict[str, Any] = {}
    key = settings.api_key_for(provider)
    if key:
        kwargs["api_key"] = key
    if provider == "azure":
        kwargs["api_base"] = settings.azure_openai_endpoint
    if provider == "ollama":
        kwargs["api_base"] = settings.ollama_base_url
    return kwargs


def _is_quota_error(exc: Exception) -> bool:
    """Return True if the exception looks like a rate-limit / quota error."""
    settings = get_settings()
    msg = str(exc).lower()
    for marker in settings.quota_error_markers:
        if marker.lower() in msg:
            return True
    # Also check numeric HTTP status codes embedded in the message
    for marker in settings.quota_error_markers:
        if marker.isdigit() and marker in str(exc):
            return True
    return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def chat_complete(messages: list[dict], **kwargs) -> str:
    """
    Single-shot completion with automatic provider fallback.
    Returns the assistant message text.
    Raises the last exception if all providers fail.
    """
    settings = get_settings()
    providers = settings.llm_provider_list
    last_exc: Exception | None = None

    for provider, model in providers:
        litellm_model = _litellm_model_name(provider, model)
        extra = _extra_kwargs(provider)

        for attempt in range(1, settings.llm_retries_per_provider + 1):
            try:
                response = await acompletion(
                    model=litellm_model,
                    messages=messages,
                    **extra,
                    **kwargs,
                )
                if attempt > 1 or provider != providers[0][0]:
                    log.info("llm.used_fallback", provider=provider, model=model)
                return response.choices[0].message.content or ""

            except Exception as exc:
                last_exc = exc
                if _is_quota_error(exc):
                    log.warning(
                        "llm.quota_exceeded",
                        provider=provider, model=model,
                        attempt=attempt, error=str(exc)[:120],
                    )
                    break  # skip remaining retries for this provider, try next
                elif attempt < settings.llm_retries_per_provider:
                    wait = 2 ** attempt
                    log.warning(
                        "llm.retry",
                        provider=provider, model=model,
                        attempt=attempt, wait=wait, error=str(exc)[:120],
                    )
                    await asyncio.sleep(wait)
                else:
                    log.error(
                        "llm.provider_failed",
                        provider=provider, model=model, error=str(exc)[:200],
                    )
                    break  # exhausted retries, try next provider

    raise RuntimeError(
        f"All LLM providers exhausted. Last error: {last_exc}"
    ) from last_exc


async def chat_stream(messages: list[dict], **kwargs) -> AsyncGenerator[str, None]:
    """
    Streaming completion with provider fallback.
    Falls back to the next provider if the first call fails before streaming starts.
    Yields text deltas.
    """
    settings = get_settings()
    providers = settings.llm_provider_list
    last_exc: Exception | None = None

    for provider, model in providers:
        litellm_model = _litellm_model_name(provider, model)
        extra = _extra_kwargs(provider)
        try:
            response = await acompletion(
                model=litellm_model,
                messages=messages,
                stream=True,
                **extra,
                **kwargs,
            )
            async for chunk in response:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
            return  # success - stop trying providers
        except Exception as exc:
            last_exc = exc
            if _is_quota_error(exc):
                log.warning("llm.stream_quota_exceeded", provider=provider, model=model, error=str(exc)[:120])
            else:
                log.error("llm.stream_failed", provider=provider, model=model, error=str(exc)[:200])

    raise RuntimeError(f"All LLM providers exhausted for streaming. Last error: {last_exc}") from last_exc


async def list_available_providers() -> list[dict]:
    """Return each configured provider with its availability status (for /observability)."""
    settings = get_settings()
    result = []
    for provider, model in settings.llm_provider_list:
        key = settings.api_key_for(provider)
        result.append({
            "provider": provider,
            "model": model,
            "litellm_model": _litellm_model_name(provider, model),
            "configured": bool(key) or provider in ("ollama", "local"),
        })
    return result


# ---------------------------------------------------------------------------
# Message constructors
# ---------------------------------------------------------------------------

def build_system_message(content: str) -> dict:
    return {"role": "system", "content": content}

def build_user_message(content: str) -> dict:
    return {"role": "user", "content": content}

def build_assistant_message(content: str) -> dict:
    return {"role": "assistant", "content": content}
