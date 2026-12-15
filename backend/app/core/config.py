from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        str_min_length=1,
        str_strip_whitespace=True,
    )

    database_url: str
    cors_origins: list[str]
    jwt_secret_key: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_vision_model: str
    oss_endpoint: str
    oss_bucket: str
    oss_access_key_id: str
    oss_access_key_secret: str
    langfuse_base_url: str
    langfuse_public_key: str
    langfuse_secret_key: str


@lru_cache
def get_settings() -> Settings:
    return Settings()
