"""Data source connectors for public records and APIs."""

from digger.sources.base import BaseSource
from digger.sources.google import GoogleSource
from digger.sources.github import GitHubSource
from digger.sources.social import (
    TwitterSource,
    LinkedInSource,
    FacebookSource,
)
from digger.sources.whois_source import WhoisSource
from digger.sources.court import CourtRecordsSource
from digger.sources.corporate import OpenCorporatesSource, SECEdgarSource
from digger.sources.hibp import HIBPSource

ALL_SOURCES: list[type[BaseSource]] = [
    GoogleSource,
    GitHubSource,
    TwitterSource,
    LinkedInSource,
    FacebookSource,
    WhoisSource,
    CourtRecordsSource,
    OpenCorporatesSource,
    SECEdgarSource,
    HIBPSource,
]

__all__ = [
    "BaseSource",
    "ALL_SOURCES",
    "GoogleSource",
    "GitHubSource",
    "TwitterSource",
    "LinkedInSource",
    "FacebookSource",
    "WhoisSource",
    "CourtRecordsSource",
    "OpenCorporatesSource",
    "SECEdgarSource",
    "HIBPSource",
]
