from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Groq (free tier — console.groq.com/keys)
    groq_api_key: str

    # Database
    database_url: str = "sqlite:///./jobs.db"

    # JobSpy search — controls what gets scraped
    job_sites: list[str] = Field(default_factory=lambda: ["indeed", "linkedin"])
    search_terms: list[str] = Field(default_factory=list)
    search_locations: list[str] = Field(default_factory=lambda: ["United States"])
    results_per_search: int = Field(default=50, ge=1, le=200)

    # Job filtering — controls what survives dedup/filter
    target_locations: list[str] = Field(default_factory=list)
    exclude_locations: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    top_n_applications: int = Field(default=5, ge=1, le=20)

    # User profile (injected into LLM ranking + email drafts)
    your_name: str
    your_email: str
    your_phone: str = ""
    your_profile: str

    @field_validator("job_sites", "search_terms", "search_locations", "target_locations", "exclude_locations", "target_roles", mode="before")
    @classmethod
    def _parse_csv(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @field_validator("your_profile", mode="before")
    @classmethod
    def _strip_profile(cls, v: str) -> str:
        return v.strip()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
