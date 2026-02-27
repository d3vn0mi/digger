"""Configuration management for Digger."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field


class APIKeys(BaseModel):
    """API keys for various data sources."""

    github_token: str | None = None
    hibp_api_key: str | None = None
    opencorporates_api_key: str | None = None

    @classmethod
    def from_env(cls) -> APIKeys:
        return cls(
            github_token=os.getenv("DIGGER_GITHUB_TOKEN") or os.getenv("GITHUB_TOKEN"),
            hibp_api_key=os.getenv("DIGGER_HIBP_API_KEY"),
            opencorporates_api_key=os.getenv("DIGGER_OPENCORPORATES_API_KEY"),
        )


class Config(BaseModel):
    """Application configuration."""

    # Data directory
    data_dir: Path = Field(default_factory=lambda: Path.home() / ".digger")
    db_path: Path | None = None  # Defaults to data_dir / "digger.db"
    reports_dir: Path | None = None  # Defaults to data_dir / "reports"

    # Search settings
    search_timeout: float = 15.0
    max_concurrent_sources: int = 5
    enable_google_scraping: bool = True

    # API keys
    api_keys: APIKeys = Field(default_factory=APIKeys.from_env)

    # Web UI
    web_host: str = "127.0.0.1"
    web_port: int = 8000

    def model_post_init(self, __context: object) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.db_path is None:
            self.db_path = self.data_dir / "digger.db"
        if self.reports_dir is None:
            self.reports_dir = self.data_dir / "reports"
            self.reports_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def load(cls) -> Config:
        """Load config from environment and defaults."""
        data_dir = os.getenv("DIGGER_DATA_DIR")
        kwargs: dict[str, object] = {}
        if data_dir:
            kwargs["data_dir"] = Path(data_dir)
        return cls(**kwargs)
