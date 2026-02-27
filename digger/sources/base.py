"""Base class for all data source connectors."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import httpx

from digger.models import DataSource, PersonProfile, SearchRequest

logger = logging.getLogger(__name__)


class BaseSource(ABC):
    """Abstract base for data source connectors."""

    source_type: DataSource
    display_name: str = "Unknown Source"
    requires_api_key: bool = False

    def __init__(self, api_key: str | None = None, timeout: float = 15.0):
        self.api_key = api_key
        self.timeout = timeout

    @abstractmethod
    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        """Search this source and enrich the profile with found data.

        Args:
            request: The search parameters.
            profile: The existing profile to enrich.

        Returns:
            The enriched profile.
        """
        ...

    def _get_client(self, **kwargs: object) -> httpx.AsyncClient:
        """Create an HTTP client with common settings."""
        return httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                ),
            },
            **kwargs,  # type: ignore[arg-type]
        )

    def _log_search(self, query: str) -> None:
        logger.info("[%s] Searching for: %s", self.display_name, query)

    def _log_found(self, what: str) -> None:
        logger.info("[%s] Found: %s", self.display_name, what)

    def _log_error(self, msg: str, exc: Exception | None = None) -> None:
        logger.warning("[%s] %s: %s", self.display_name, msg, exc)
