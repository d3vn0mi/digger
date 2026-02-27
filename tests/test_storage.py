"""Tests for profile storage."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from digger.models import EmailAddress, PersonProfile, SocialProfile
from digger.services.storage import ProfileStorage


@pytest.fixture
def storage(tmp_path):
    return ProfileStorage(tmp_path / "test.db")


@pytest.fixture
def sample_profile():
    return PersonProfile(
        full_name="John Doe",
        search_query="name=John Doe",
        emails=[EmailAddress(email="john@example.com")],
        social_profiles=[SocialProfile(platform="GitHub", username="johndoe")],
    )


@pytest.mark.asyncio
async def test_save_and_get(storage, sample_profile):
    profile_id = await storage.save(sample_profile)
    assert profile_id == sample_profile.id

    retrieved = await storage.get(profile_id)
    assert retrieved is not None
    assert retrieved.full_name == "John Doe"
    assert retrieved.emails[0].email == "john@example.com"


@pytest.mark.asyncio
async def test_search(storage, sample_profile):
    await storage.save(sample_profile)

    results = await storage.search("John")
    assert len(results) == 1
    assert results[0].full_name == "John Doe"

    results = await storage.search("nonexistent")
    assert len(results) == 0


@pytest.mark.asyncio
async def test_list_all(storage):
    for i in range(5):
        p = PersonProfile(full_name=f"Person {i}", search_query=f"q{i}")
        await storage.save(p)

    results = await storage.list_all()
    assert len(results) == 5


@pytest.mark.asyncio
async def test_delete(storage, sample_profile):
    await storage.save(sample_profile)

    deleted = await storage.delete(sample_profile.id)
    assert deleted is True

    result = await storage.get(sample_profile.id)
    assert result is None


@pytest.mark.asyncio
async def test_delete_nonexistent(storage):
    deleted = await storage.delete("nonexistent")
    assert deleted is False


@pytest.mark.asyncio
async def test_count(storage):
    assert await storage.count() == 0

    for i in range(3):
        p = PersonProfile(full_name=f"Person {i}", search_query=f"q{i}")
        await storage.save(p)

    assert await storage.count() == 3


@pytest.mark.asyncio
async def test_update_profile(storage, sample_profile):
    await storage.save(sample_profile)

    # Update the profile
    sample_profile.emails.append(EmailAddress(email="john2@example.com"))
    await storage.save(sample_profile)

    retrieved = await storage.get(sample_profile.id)
    assert len(retrieved.emails) == 2
