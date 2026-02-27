"""Search orchestration engine - coordinates all data sources."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from digger.config import Config
from digger.models import DataSource, PersonProfile, SearchRequest
from digger.sources import ALL_SOURCES
from digger.sources.base import BaseSource

logger = logging.getLogger(__name__)


class SearchEngine:
    """Orchestrates person searches across all configured data sources."""

    def __init__(self, config: Config | None = None):
        self.config = config or Config.load()
        self._sources: list[BaseSource] = []
        self._init_sources()

    def _init_sources(self) -> None:
        """Initialize all source connectors with API keys."""
        api_key_map: dict[DataSource, str | None] = {
            DataSource.GITHUB: self.config.api_keys.github_token,
            DataSource.HAVE_I_BEEN_PWNED: self.config.api_keys.hibp_api_key,
            DataSource.OPENCORPORATES: self.config.api_keys.opencorporates_api_key,
        }

        for source_cls in ALL_SOURCES:
            api_key = api_key_map.get(source_cls.source_type)
            # Skip sources that require API keys if we don't have one
            if source_cls.requires_api_key and not api_key:
                logger.info(
                    "Skipping %s (no API key configured)", source_cls.display_name
                )
                continue
            self._sources.append(
                source_cls(api_key=api_key, timeout=self.config.search_timeout)
            )

    @property
    def active_sources(self) -> list[str]:
        return [s.display_name for s in self._sources]

    async def search(
        self,
        request: SearchRequest,
        on_source_complete: callable | None = None,
    ) -> PersonProfile:
        """Execute a full search across all sources.

        Args:
            request: Search parameters.
            on_source_complete: Optional callback(source_name, profile) called
                after each source finishes.

        Returns:
            Aggregated PersonProfile.
        """
        profile = PersonProfile(
            full_name=request.name,
            search_query=request.query_summary,
        )

        if request.email:
            from digger.models import EmailAddress

            profile.emails.append(EmailAddress(email=request.email))

        # Determine which sources to use
        sources = self._sources
        if request.sources:
            sources = [s for s in sources if s.source_type in request.sources]

        # Run sources with concurrency limit
        semaphore = asyncio.Semaphore(self.config.max_concurrent_sources)

        async def _run_source(source: BaseSource) -> None:
            async with semaphore:
                try:
                    logger.info("Starting search: %s", source.display_name)
                    await source.search(request, profile)
                    if on_source_complete:
                        on_source_complete(source.display_name, profile)
                except Exception as exc:
                    logger.error(
                        "Source %s failed: %s", source.display_name, exc
                    )

        # Google first (to discover social profiles), then the rest in parallel
        google_sources = [s for s in sources if s.source_type == DataSource.GOOGLE]
        other_sources = [s for s in sources if s.source_type != DataSource.GOOGLE]

        # Phase 1: Google search (discovers social profile URLs)
        for source in google_sources:
            await _run_source(source)

        # Phase 2: All other sources in parallel
        if other_sources:
            await asyncio.gather(*[_run_source(s) for s in other_sources])

        profile.updated_at = datetime.utcnow()
        return profile

    async def search_single_source(
        self,
        request: SearchRequest,
        source_type: DataSource,
    ) -> PersonProfile:
        """Search using only a single specific source."""
        source = next(
            (s for s in self._sources if s.source_type == source_type), None
        )
        if not source:
            raise ValueError(f"Source {source_type} not available")

        profile = PersonProfile(
            full_name=request.name,
            search_query=request.query_summary,
        )
        await source.search(request, profile)
        profile.updated_at = datetime.utcnow()
        return profile
