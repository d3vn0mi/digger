"""Tests for report generation."""

from pathlib import Path

import pytest

from digger.models import (
    EmailAddress,
    Employment,
    PersonProfile,
    SocialProfile,
    DataSource,
)
from digger.services.report import generate_html_report, generate_json_report


@pytest.fixture
def sample_profile():
    return PersonProfile(
        full_name="Jane Investigator",
        search_query="name=Jane Investigator",
        emails=[
            EmailAddress(email="jane@example.com", source=DataSource.GITHUB),
        ],
        social_profiles=[
            SocialProfile(
                platform="GitHub",
                username="janeinv",
                followers=500,
                bio="Security researcher",
            ),
            SocialProfile(
                platform="LinkedIn",
                username="jane-investigator",
                display_name="Jane Investigator",
            ),
        ],
        employment=[
            Employment(company="SecureCo", title="Lead Investigator", current=True),
        ],
    )


def test_generate_json_report(tmp_path, sample_profile):
    output = tmp_path / "report.json"
    result = generate_json_report(sample_profile, output)
    assert result == output
    assert output.exists()

    content = output.read_text()
    assert "Jane Investigator" in content
    assert "jane@example.com" in content


def test_generate_html_report(sample_profile):
    html = generate_html_report(sample_profile)
    assert "Jane Investigator" in html
    assert "jane@example.com" in html
    assert "GitHub" in html
    assert "SecureCo" in html


def test_generate_html_report_to_file(tmp_path, sample_profile):
    output = tmp_path / "report.html"
    html = generate_html_report(sample_profile, output)
    assert output.exists()
    assert "Jane Investigator" in output.read_text()
