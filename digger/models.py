"""Core data models for person profiles and search results."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DataSource(str, Enum):
    """Enumeration of supported data sources."""

    GOOGLE = "google"
    GITHUB = "github"
    LINKEDIN = "linkedin"
    TWITTER = "twitter"
    FACEBOOK = "facebook"
    WHOIS = "whois"
    COURT_RECORDS = "court_records"
    VOTER_RECORDS = "voter_records"
    PROPERTY_RECORDS = "property_records"
    SEC_EDGAR = "sec_edgar"
    OPENCORPORATES = "opencorporates"
    HAVE_I_BEEN_PWNED = "haveibeenpwned"
    MANUAL = "manual"


class Confidence(str, Enum):
    """Confidence level for a data point."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SourceRecord(BaseModel):
    """A single piece of data from a specific source."""

    source: DataSource
    field: str
    value: Any
    confidence: Confidence = Confidence.MEDIUM
    url: str | None = None
    retrieved_at: datetime = Field(default_factory=datetime.utcnow)
    raw_data: dict[str, Any] | None = None


class Address(BaseModel):
    """Physical address."""

    street: str | None = None
    city: str | None = None
    state: str | None = None
    zip_code: str | None = None
    country: str | None = None
    source: DataSource | None = None
    current: bool = True

    def one_line(self) -> str:
        parts = [p for p in [self.street, self.city, self.state, self.zip_code, self.country] if p]
        return ", ".join(parts)


class PhoneNumber(BaseModel):
    """Phone number with metadata."""

    number: str
    phone_type: str | None = None  # mobile, landline, voip
    carrier: str | None = None
    source: DataSource | None = None


class EmailAddress(BaseModel):
    """Email address with metadata."""

    email: str
    verified: bool = False
    source: DataSource | None = None
    breaches: list[str] = Field(default_factory=list)


class SocialProfile(BaseModel):
    """Social media or online profile."""

    platform: str
    username: str | None = None
    url: str | None = None
    display_name: str | None = None
    bio: str | None = None
    followers: int | None = None
    following: int | None = None
    posts_count: int | None = None
    joined_date: str | None = None
    last_active: str | None = None
    profile_image_url: str | None = None
    source: DataSource | None = None


class Employment(BaseModel):
    """Employment record."""

    company: str
    title: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    current: bool = False
    source: DataSource | None = None


class Education(BaseModel):
    """Education record."""

    institution: str
    degree: str | None = None
    field_of_study: str | None = None
    start_year: int | None = None
    end_year: int | None = None
    source: DataSource | None = None


class DomainRecord(BaseModel):
    """Domain/WHOIS record."""

    domain: str
    registrant_name: str | None = None
    registrant_org: str | None = None
    registrant_email: str | None = None
    creation_date: str | None = None
    expiry_date: str | None = None
    registrar: str | None = None
    source: DataSource = DataSource.WHOIS


class CourtRecord(BaseModel):
    """Court/legal record."""

    case_number: str | None = None
    court: str | None = None
    case_type: str | None = None
    filing_date: str | None = None
    status: str | None = None
    parties: list[str] = Field(default_factory=list)
    description: str | None = None
    url: str | None = None
    source: DataSource = DataSource.COURT_RECORDS


class PropertyRecord(BaseModel):
    """Property ownership record."""

    address: str | None = None
    owner_name: str | None = None
    purchase_date: str | None = None
    purchase_price: str | None = None
    assessed_value: str | None = None
    property_type: str | None = None
    source: DataSource = DataSource.PROPERTY_RECORDS


class CorporateRecord(BaseModel):
    """Corporate/business affiliation."""

    company_name: str
    role: str | None = None
    company_number: str | None = None
    jurisdiction: str | None = None
    status: str | None = None
    incorporation_date: str | None = None
    url: str | None = None
    source: DataSource | None = None


class PersonProfile(BaseModel):
    """Aggregated profile of a person from multiple data sources."""

    # Identity
    id: str = ""
    first_name: str | None = None
    last_name: str | None = None
    full_name: str | None = None
    aliases: list[str] = Field(default_factory=list)
    date_of_birth: date | None = None
    age: int | None = None
    gender: str | None = None

    # Contact
    emails: list[EmailAddress] = Field(default_factory=list)
    phones: list[PhoneNumber] = Field(default_factory=list)
    addresses: list[Address] = Field(default_factory=list)

    # Online presence
    social_profiles: list[SocialProfile] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    domains: list[DomainRecord] = Field(default_factory=list)

    # Professional
    employment: list[Employment] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)

    # Legal & financial
    court_records: list[CourtRecord] = Field(default_factory=list)
    property_records: list[PropertyRecord] = Field(default_factory=list)
    corporate_records: list[CorporateRecord] = Field(default_factory=list)

    # Data lineage
    source_records: list[SourceRecord] = Field(default_factory=list)
    sources_searched: list[DataSource] = Field(default_factory=list)

    # Meta
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    search_query: str = ""
    photo_urls: list[str] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        if not self.id:
            raw = f"{self.full_name or ''}-{self.search_query}-{self.created_at.isoformat()}"
            self.id = hashlib.sha256(raw.encode()).hexdigest()[:16]

    @property
    def display_name(self) -> str:
        if self.full_name:
            return self.full_name
        parts = [p for p in [self.first_name, self.last_name] if p]
        return " ".join(parts) if parts else "Unknown"

    @property
    def source_count(self) -> int:
        return len(self.sources_searched)

    @property
    def data_points_count(self) -> int:
        return len(self.source_records)

    def to_summary_dict(self) -> dict[str, Any]:
        """Return a flat summary for display."""
        return {
            "id": self.id,
            "name": self.display_name,
            "aliases": self.aliases,
            "emails": [e.email for e in self.emails],
            "phones": [p.number for p in self.phones],
            "addresses": [a.one_line() for a in self.addresses],
            "social_profiles": [
                f"{s.platform}: {s.url or s.username}" for s in self.social_profiles
            ],
            "employment": [
                f"{e.title or 'Role'} at {e.company}" for e in self.employment
            ],
            "education": [
                f"{ed.degree or 'Degree'} from {ed.institution}" for ed in self.education
            ],
            "domains": [d.domain for d in self.domains],
            "corporate_records": [c.company_name for c in self.corporate_records],
            "court_records_count": len(self.court_records),
            "property_records_count": len(self.property_records),
            "sources_searched": [s.value for s in self.sources_searched],
            "data_points": self.data_points_count,
        }

    def to_json(self, indent: int = 2) -> str:
        return self.model_dump_json(indent=indent)


class SearchRequest(BaseModel):
    """Input parameters for a person search."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    username: str | None = None
    location: str | None = None
    company: str | None = None
    domain: str | None = None
    sources: list[DataSource] | None = None  # None = all sources

    @property
    def query_summary(self) -> str:
        parts = []
        if self.name:
            parts.append(f"name={self.name}")
        if self.email:
            parts.append(f"email={self.email}")
        if self.phone:
            parts.append(f"phone={self.phone}")
        if self.username:
            parts.append(f"username={self.username}")
        if self.location:
            parts.append(f"location={self.location}")
        if self.company:
            parts.append(f"company={self.company}")
        return ", ".join(parts) if parts else "empty query"
