from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    generation_model: str = "openai/gpt-4.1-mini"
    judge_model: str = "openai/gpt-4.1-mini"

    overmind_api_key: str = ""
    overmind_service_name: str = "mirage-backend"
    overmind_environment: str = "development"

    cors_origins: str = "http://localhost:3000"

    demo_seed: int = 42
    demo_mode: bool = True

    fraud_threshold_allow: float = 40.0
    fraud_threshold_block: float = 70.0
    fraud_threshold_review_resolve: float = 55.0

    llm_timeout_seconds: float = 12.0
    turn_delay_seconds: float = 2.5

    tavily_api_key: str = ""
    tavily_search_depth: str = "basic"
    tavily_max_results: int = 3
    tavily_context_max_tokens: int = 500
    tavily_timeout_seconds: float = 15.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_openrouter(self) -> bool:
        return bool(self.openrouter_api_key)

    @property
    def has_tavily(self) -> bool:
        return bool(self.tavily_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
