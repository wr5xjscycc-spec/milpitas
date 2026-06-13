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

    llm_selftrained_base_url: str = "http://localhost:11434/v1"
    llm_selftrained_model: str = "gemma4:e2b"

    llm_route_teacher_summary: str = "openai/gpt-oss-120b:free"
    llm_route_parent_update: str = "openai/gpt-oss-120b:free"
    llm_route_concept_sequencing: str = "openai/gpt-oss-120b:free"
    llm_route_intervention_disambiguation: str = "openai/gpt-oss-20b:free"
    llm_route_question_generation: str = "anthropic/claude-haiku-4-5-20251001"

    echomind_api_key: str = ""
