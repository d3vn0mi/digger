"""Tests for the search engine orchestration."""

from unittest.mock import AsyncMock, patch

import pytest

from digger.config import Config
from digger.models import (
    DataSource,
    EmailAddress,
    PersonProfile,
    SearchRequest,
    SocialProfile,
)
from digger.services.search_engine import SearchEngine
from digger.sources.base import BaseSource


class MockSource(BaseSource):
    """A mock data source for testing."""

    source_type = DataSource.GOOGLE
    display_name = "Mock Source"

    def __init__(self):
        super().__init__()
        self.search_called = False

    async def search(self, request, profile):
        self.search_called = True
        profile.sources_searched.append(self.source_type)
        profile.emails.append(
            EmailAddress(email="found@mock.com", source=self.source_type)
        )
        return profile


class TestSearchEngine:
    @pytest.mark.asyncio
    async def test_search_creates_profile(self):
        config = Config(data_dir="/tmp/digger-test")
        engine = SearchEngine(config)

        # Replace sources with mock
        mock_source = MockSource()
        engine._sources = [mock_source]

        request = SearchRequest(name="John Doe")
        profile = await engine.search(request)

        assert profile.full_name == "John Doe"
        assert mock_source.search_called

    @pytest.mark.asyncio
    async def test_search_with_email(self):
        config = Config(data_dir="/tmp/digger-test")
        engine = SearchEngine(config)
        engine._sources = [MockSource()]

        request = SearchRequest(name="John Doe", email="john@test.com")
        profile = await engine.search(request)

        # Should have the pre-existing email + mock-found email
        emails = [e.email for e in profile.emails]
        assert "john@test.com" in emails

    @pytest.mark.asyncio
    async def test_callback_called(self):
        config = Config(data_dir="/tmp/digger-test")
        engine = SearchEngine(config)
        engine._sources = [MockSource()]

        completed = []

        def callback(name, profile):
            completed.append(name)

        request = SearchRequest(name="Test")
        await engine.search(request, on_source_complete=callback)

        assert "Mock Source" in completed

    def test_active_sources_list(self):
        config = Config(data_dir="/tmp/digger-test")
        engine = SearchEngine(config)
        # Should have at least some sources that don't need API keys
        assert len(engine.active_sources) > 0
