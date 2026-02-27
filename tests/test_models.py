"""Tests for core data models."""

from datetime import datetime

from digger.models import (
    Address,
    Confidence,
    CorporateRecord,
    CourtRecord,
    DataSource,
    DomainRecord,
    EmailAddress,
    Employment,
    PersonProfile,
    PhoneNumber,
    SearchRequest,
    SocialProfile,
    SourceRecord,
)


class TestPersonProfile:
    def test_create_empty_profile(self):
        profile = PersonProfile()
        assert profile.id  # auto-generated
        assert profile.display_name == "Unknown"
        assert profile.source_count == 0
        assert profile.data_points_count == 0

    def test_create_profile_with_name(self):
        profile = PersonProfile(first_name="John", last_name="Doe")
        assert profile.display_name == "John Doe"

    def test_full_name_takes_precedence(self):
        profile = PersonProfile(
            first_name="John", last_name="Doe", full_name="Jonathan Doe"
        )
        assert profile.display_name == "Jonathan Doe"

    def test_profile_id_is_deterministic(self):
        """Profiles with the same data at the same time get the same ID."""
        ts = datetime(2024, 1, 1, 12, 0, 0)
        p1 = PersonProfile(full_name="John Doe", search_query="test", created_at=ts)
        p2 = PersonProfile(full_name="John Doe", search_query="test", created_at=ts)
        assert p1.id == p2.id

    def test_to_summary_dict(self):
        profile = PersonProfile(
            full_name="Jane Smith",
            emails=[EmailAddress(email="jane@example.com")],
            phones=[PhoneNumber(number="+1234567890")],
            social_profiles=[
                SocialProfile(platform="GitHub", username="janesmith")
            ],
            employment=[Employment(company="Acme Corp", title="Engineer")],
        )
        summary = profile.to_summary_dict()
        assert summary["name"] == "Jane Smith"
        assert "jane@example.com" in summary["emails"]
        assert "+1234567890" in summary["phones"]
        assert len(summary["social_profiles"]) == 1
        assert len(summary["employment"]) == 1

    def test_to_json_roundtrip(self):
        profile = PersonProfile(
            full_name="Test User",
            emails=[EmailAddress(email="test@test.com", source=DataSource.GITHUB)],
            social_profiles=[
                SocialProfile(platform="GitHub", username="testuser", followers=100)
            ],
        )
        json_str = profile.to_json()
        restored = PersonProfile.model_validate_json(json_str)
        assert restored.full_name == "Test User"
        assert restored.emails[0].email == "test@test.com"
        assert restored.social_profiles[0].followers == 100

    def test_addresses(self):
        addr = Address(
            street="123 Main St",
            city="Springfield",
            state="IL",
            zip_code="62701",
            country="US",
        )
        assert "123 Main St" in addr.one_line()
        assert "Springfield" in addr.one_line()

    def test_source_records(self):
        profile = PersonProfile(full_name="Test")
        profile.source_records.append(
            SourceRecord(
                source=DataSource.GOOGLE,
                field="web_result",
                value="Some result",
                confidence=Confidence.HIGH,
            )
        )
        profile.sources_searched.append(DataSource.GOOGLE)
        assert profile.data_points_count == 1
        assert profile.source_count == 1


class TestSearchRequest:
    def test_query_summary_name_only(self):
        req = SearchRequest(name="John Doe")
        assert "name=John Doe" in req.query_summary

    def test_query_summary_multiple_fields(self):
        req = SearchRequest(name="John", email="john@test.com", company="Acme")
        summary = req.query_summary
        assert "name=John" in summary
        assert "email=john@test.com" in summary
        assert "company=Acme" in summary

    def test_empty_query_summary(self):
        req = SearchRequest()
        assert req.query_summary == "empty query"


class TestEmailAddress:
    def test_breach_data(self):
        email = EmailAddress(
            email="test@example.com",
            breaches=["LinkedIn", "Adobe"],
            source=DataSource.HAVE_I_BEEN_PWNED,
        )
        assert len(email.breaches) == 2
        assert "LinkedIn" in email.breaches


class TestCorporateRecord:
    def test_corporate_record(self):
        record = CorporateRecord(
            company_name="Acme Corp",
            role="Director",
            jurisdiction="us_de",
            status="Active",
            source=DataSource.OPENCORPORATES,
        )
        assert record.company_name == "Acme Corp"
        assert record.role == "Director"


class TestDomainRecord:
    def test_domain_record(self):
        record = DomainRecord(
            domain="example.com",
            registrant_name="John Doe",
            creation_date="2020-01-01",
        )
        assert record.domain == "example.com"
        assert record.source == DataSource.WHOIS
