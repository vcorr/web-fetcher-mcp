from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    api_key: str = ""
    log_level: str = "INFO"
    max_markdown_words: int = 50_000
    fallback_word_threshold: int = 50

    model_config = {"env_prefix": "WEB_FETCHER_"}


settings = Settings()
