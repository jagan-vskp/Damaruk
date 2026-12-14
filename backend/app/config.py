from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Damaruk API"
    database_url: str = "sqlite:///./data/damaruk.db"
    ui_origin: str = "http://127.0.0.1:5173"
    mcp_servers_json: str = "{}"
    web_request_timeout_seconds: float = 10.0
    web_max_response_bytes: int = 1_000_000
    tool_call_timeout_seconds: float = 120.0
    max_tool_calls_per_request: int = 3
    llm_request_timeout_seconds: float = 120.0
    llm_base_url: str | None = "http://127.0.0.1:11434/v1"
    llm_api_key: str | None = None
    llm_model: str | None = "mistral:latest"

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
