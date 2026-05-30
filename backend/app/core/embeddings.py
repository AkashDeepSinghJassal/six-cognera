"""
Embedding priority-chain wrapper.

Tries each provider in EMBEDDING_PROVIDERS order.
On any failure it falls back to the next provider automatically.
The last entry should ideally be a local/ model so the system always works
even with no API keys.

Configure via .env:
    EMBEDDING_PROVIDERS=openai/text-embedding-3-small,cohere/embed-english-v3.0,local/all-MiniLM-L6-v2

Supported provider prefixes:
    openai/   -> OpenAI embeddings     (OPENAI_API_KEY)
    azure/    -> Azure OpenAI embed    (AZURE_OPENAI_API_KEY + AZURE_OPENAI_ENDPOINT)
    cohere/   -> Cohere embed          (COHERE_API_KEY)
    local/    -> sentence-transformers (no key, model = HuggingFace repo id)
"""
from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Sequence
import structlog

from app.core.config import get_settings

log = structlog.get_logger()


# ---------------------------------------------------------------------------
# Per-provider dimension lookup (used when no test embed is done)
# ---------------------------------------------------------------------------
_KNOWN_DIMENSIONS: dict[str, int] = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
    "embed-english-v3.0": 1024,
    "embed-multilingual-v3.0": 1024,
    "all-MiniLM-L6-v2": 384,
    "all-mpnet-base-v2": 768,
    "bge-small-en-v1.5": 384,
    "bge-base-en-v1.5": 768,
    "bge-large-en-v1.5": 1024,
    "e5-small-v2": 384,
    "e5-base-v2": 768,
    "e5-large-v2": 1024,
    "paraphrase-multilingual-MiniLM-L12-v2": 384,
}


# ---------------------------------------------------------------------------
# Provider implementations
# ---------------------------------------------------------------------------

async def _embed_openai(texts: list[str], model: str, api_key: str, api_base: str = "") -> list[list[float]]:
    import litellm
    kwargs: dict = {"model": model, "input": texts, "api_key": api_key}
    if api_base:
        kwargs["api_base"] = api_base
    response = await litellm.aembedding(**kwargs)
    return [item["embedding"] for item in response.data]


async def _embed_cohere(texts: list[str], model: str, api_key: str) -> list[list[float]]:
    import litellm
    response = await litellm.aembedding(model=f"cohere/{model}", input=texts, api_key=api_key)
    return [item["embedding"] for item in response.data]


def _embed_local_sync(texts: list[str], model: str) -> list[list[float]]:
    """Run sentence-transformers synchronously (called via executor)."""
    from sentence_transformers import SentenceTransformer
    # Cache loaded models in module-level dict to avoid reloading
    if model not in _local_model_cache:
        log.info("embeddings.loading_local_model", model=model)
        _local_model_cache[model] = SentenceTransformer(model)
        log.info("embeddings.local_model_ready", model=model)
    st = _local_model_cache[model]
    return st.encode(texts, normalize_embeddings=True).tolist()


_local_model_cache: dict[str, object] = {}


async def _embed_local(texts: list[str], model: str) -> list[list[float]]:
    return await asyncio.get_event_loop().run_in_executor(
        None, _embed_local_sync, texts, model
    )


# ---------------------------------------------------------------------------
# Public EmbeddingModel class with priority-chain fallback
# ---------------------------------------------------------------------------

class EmbeddingModel:
    """
    Tries each configured embedding provider in priority order.
    Falls back to the next provider on any failure.
    Thread-safe: local models are cached and loaded once per process.
    """

    def __init__(self) -> None:
        self._active_provider: tuple[str, str] | None = None
        self._dimension: int | None = None

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        settings = get_settings()
        providers = settings.embedding_provider_list
        last_exc: Exception | None = None

        for provider, model in providers:
            try:
                result = await self._call_provider(provider, model, list(texts))
                # Remember which provider succeeded
                if self._active_provider != (provider, model):
                    self._active_provider = (provider, model)
                    self._dimension = len(result[0]) if result else _KNOWN_DIMENSIONS.get(model)
                    log.info("embeddings.active_provider", provider=provider, model=model, dim=self._dimension)
                return result
            except Exception as exc:
                last_exc = exc
                log.warning(
                    "embeddings.provider_failed",
                    provider=provider, model=model, error=str(exc)[:120],
                )

        raise RuntimeError(
            f"All embedding providers exhausted. Last error: {last_exc}"
        ) from last_exc

    async def embed_one(self, text: str) -> list[float]:
        results = await self.embed([text])
        return results[0]

    @staticmethod
    async def _call_provider(provider: str, model: str, texts: list[str]) -> list[list[float]]:
        settings = get_settings()

        if provider == "openai":
            if not settings.openai_api_key:
                raise ValueError("OPENAI_API_KEY not set")
            return await _embed_openai(texts, model, settings.openai_api_key)

        if provider == "azure":
            if not settings.azure_openai_api_key:
                raise ValueError("AZURE_OPENAI_API_KEY not set")
            return await _embed_openai(
                texts,
                f"azure/{model}",
                settings.azure_openai_api_key,
                settings.azure_openai_endpoint,
            )

        if provider == "cohere":
            if not settings.cohere_api_key:
                raise ValueError("COHERE_API_KEY not set")
            return await _embed_cohere(texts, model, settings.cohere_api_key)

        if provider == "local":
            return await _embed_local(texts, model)

        raise ValueError(f"Unknown embedding provider: {provider}")

    @property
    def dimension(self) -> int:
        """Best-effort dimension - from active provider or known defaults."""
        if self._dimension:
            return self._dimension
        settings = get_settings()
        providers = settings.embedding_provider_list
        for _, model in providers:
            if model in _KNOWN_DIMENSIONS:
                return _KNOWN_DIMENSIONS[model]
        return 384  # safe fallback

    @property
    def active_provider(self) -> str:
        if self._active_provider:
            return f"{self._active_provider[0]}/{self._active_provider[1]}"
        return "not yet used"

    async def status(self) -> list[dict]:
        """Return per-provider status (for /observability)."""
        settings = get_settings()
        result = []
        for provider, model in settings.embedding_provider_list:
            key = settings.api_key_for(provider)
            result.append({
                "provider": provider,
                "model": model,
                "configured": bool(key) or provider == "local",
                "active": self._active_provider == (provider, model),
                "dimension": _KNOWN_DIMENSIONS.get(model),
            })
        return result


@lru_cache
def get_embedding_model() -> EmbeddingModel:
    return EmbeddingModel()
