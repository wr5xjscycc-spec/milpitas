from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str = ""
    anthropic_api_key: str = ""
    database_url: str = "postgresql+psycopg://echomind:echomind@localhost:5432/echomind"
    redis_url: str = "redis://localhost:6379/0"

    llm_provider: str = "openrouter"

    llm_route_teacher_summary: str = "anthropic/claude-sonnet-4-6"
    llm_route_parent_update: str = "anthropic/claude-sonnet-4-6"
    llm_route_concept_sequencing: str = "google/gemini-2.0-flash-exp:free"
    llm_route_intervention_disambiguation: str = "google/gemini-2.0-flash-exp:free"
