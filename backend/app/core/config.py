from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # -------------------------------------------------------------------------
    # LLM provider priority chain
    # Comma-separated list of "provider/model" pairs tried in order.
    # On rate-limit / quota errors the next provider is used automatically.
    #
    # Supported provider prefixes:
    #   openai/      -> OpenAI API  (needs OPENAI_API_KEY)
    #   anthropic/   -> Anthropic   (needs ANTHROPIC_API_KEY)
    #   azure/       -> Azure OpenAI (needs AZURE_OPENAI_API_KEY + AZURE_OPENAI_ENDPOINT)
    #   ollama/      -> local Ollama (no key, needs Ollama running on OLLAMA_BASE_URL)
    #   groq/        -> Groq cloud   (needs GROQ_API_KEY)
    #   cohere/      -> Cohere       (needs COHERE_API_KEY)
    #
    # Example:
    #   LLM_PROVIDERS=openai/gpt-4o,anthropic/claude-3-5-sonnet-20241022,ollama/llama3
    # -------------------------------------------------------------------------
    llm_providers: str = "groq/llama-3.3-70b-versatile,openai/gpt-4o,anthropic/claude-3-5-sonnet-20241022"

    # Individual API keys (referenced by the provider prefix above)
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    groq_api_key: str = ""
    cohere_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    # -------------------------------------------------------------------------
    # Embedding provider priority chain
    # Comma-separated list of "provider/model" pairs tried in order.
    # The first one that succeeds is used; falls back automatically.
    #
    # Supported provider prefixes:
    #   openai/      -> OpenAI embeddings   (needs OPENAI_API_KEY)
    #   azure/       -> Azure OpenAI embed  (needs AZURE_OPENAI_API_KEY)
    #   cohere/      -> Cohere embed        (needs COHERE_API_KEY)
    #   local/       -> sentence-transformers (no key, model name = HF repo id)
    #
    # Example:
    #   EMBEDDING_PROVIDERS=openai/text-embedding-3-small,local/all-MiniLM-L6-v2
    # -------------------------------------------------------------------------
    embedding_providers: str = "openai/text-embedding-3-small,local/all-MiniLM-L6-v2"

    # -------------------------------------------------------------------------
    # Fallback behaviour tuning
    # -------------------------------------------------------------------------
    # Max retries per provider before moving to next
    llm_retries_per_provider: int = 2
    # HTTP status codes / exception substrings treated as "quota exceeded" -> skip provider
    llm_quota_error_codes: str = "429,529,RateLimitError,QuotaExceeded,overloaded"

    # Storage
    chroma_persist_dir: str = "./data/chroma"
    database_url: str = "sqlite+aiosqlite:///./data/brain.db"
    blob_dir: str = "./data/blobs"

    # Connectors
    jira_url: str = ""
    jira_email: str = ""
    jira_token: str = ""
    jira_projects: str = ""

    confluence_url: str = ""
    confluence_email: str = ""
    confluence_token: str = ""
    confluence_spaces: str = ""

    teams_tenant_id: str = ""
    teams_client_id: str = ""
    teams_client_secret: str = ""

    # App
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    # --------------- derived helpers -----------------------------------------

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    @property
    def llm_provider_list(self) -> list[tuple[str, str]]:
        """Return [(provider, model), ...] in priority order."""
        return _parse_provider_list(self.llm_providers)

    @property
    def embedding_provider_list(self) -> list[tuple[str, str]]:
        """Return [(provider, model), ...] in priority order."""
        return _parse_provider_list(self.embedding_providers)

    @property
    def quota_error_markers(self) -> list[str]:
        return [m.strip() for m in self.llm_quota_error_codes.split(",") if m.strip()]

    @property
    def jira_projects_list(self) -> list[str]:
        return [p.strip() for p in self.jira_projects.split(",") if p.strip()]

    @property
    def confluence_spaces_list(self) -> list[str]:
        return [s.strip() for s in self.confluence_spaces.split(",") if s.strip()]

    def api_key_for(self, provider: str) -> str:
        """Return the configured API key for a given provider prefix."""
        mapping = {
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
            "azure": self.azure_openai_api_key,
            "groq": self.groq_api_key,
            "cohere": self.cohere_api_key,
            "ollama": "",
            "local": "",
        }
        return mapping.get(provider, "")

    def ensure_dirs(self) -> None:
        Path(self.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
        Path(self.blob_dir).mkdir(parents=True, exist_ok=True)
        Path("./data").mkdir(parents=True, exist_ok=True)


def _parse_provider_list(raw: str) -> list[tuple[str, str]]:
    """Parse 'openai/gpt-4o,anthropic/claude-3-5-sonnet' -> [('openai','gpt-4o'), ...]"""
    result = []
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        if "/" in entry:
            provider, model = entry.split("/", 1)
            result.append((provider.strip(), model.strip()))
        else:
            result.append(("openai", entry))
    return result


@lru_cache
def get_settings() -> Settings:
    return Settings()
