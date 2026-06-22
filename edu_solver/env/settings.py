"""
env/settings.py — Environment & runtime configuration (pydantic-settings)
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── LLM ────────────────────────────────────────────────────────
    openai_api_key: str = Field(..., description="OpenAI API key")
    llm_model: str = Field("gpt-oss-20b", description="Model identifier")

    # ── GitHub ─────────────────────────────────────────────────────
    github_token: str = Field(..., description="GitHub Personal Access Token (scope: repo)")
    github_username: str = Field(..., description="GitHub login")
    github_email: str = Field(..., description="Email used for git commits")

    # ── Platform credentials ───────────────────────────────────────
    platform_login: Optional[str] = Field(None, alias="BROJS_LOGIN")
    platform_password: Optional[str] = Field(None, alias="BROJS_PASSWORD")

    # ── Browser ────────────────────────────────────────────────────
    headless: bool = Field(True, alias="PLAYWRIGHT_HEADLESS")

    # ── Retry / fix ────────────────────────────────────────────────
    max_retries: int = Field(5, description="Max retries on transient failure")
    max_fix_attempts: int = Field(3, description="Max LLM self-heal iterations")

    # ── Observability ──────────────────────────────────────────────
    langchain_tracing_v2: bool = Field(False)
    langchain_api_key: Optional[str] = None
    langchain_project: str = Field("edu-solver")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
