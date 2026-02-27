"""WHOIS lookup connector for domain registration data."""

from __future__ import annotations

import asyncio
import re

from digger.models import (
    Confidence,
    DataSource,
    DomainRecord,
    PersonProfile,
    SearchRequest,
    SourceRecord,
)
from digger.sources.base import BaseSource


class WhoisSource(BaseSource):
    """Look up WHOIS records for domains associated with a person."""

    source_type = DataSource.WHOIS
    display_name = "WHOIS"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        self._log_search(request.domain or request.name or "unknown")
        profile.sources_searched.append(self.source_type)

        domains_to_check: list[str] = []

        # Explicit domain from request
        if request.domain:
            domains_to_check.append(request.domain)

        # Domains found in profile websites
        for url in profile.websites:
            domain = self._extract_domain(url)
            if domain and domain not in domains_to_check:
                domains_to_check.append(domain)

        # Check email domains (non-common providers)
        common_providers = {
            "gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
            "protonmail.com", "icloud.com", "aol.com", "mail.com",
        }
        for email in profile.emails:
            domain = email.email.split("@")[-1].lower()
            if domain not in common_providers and domain not in domains_to_check:
                domains_to_check.append(domain)

        for domain in domains_to_check[:5]:  # Limit to 5 lookups
            await self._lookup_domain(domain, profile)

        return profile

    async def _lookup_domain(self, domain: str, profile: PersonProfile) -> None:
        """Perform WHOIS lookup via public WHOIS API."""
        try:
            # Use a public WHOIS API
            async with self._get_client() as client:
                resp = await client.get(
                    f"https://whois.arin.net/rest/pocs;domain={domain}",
                    headers={"Accept": "application/json"},
                )

            # Fallback: use rdap (Registration Data Access Protocol) - modern WHOIS
            async with self._get_client() as client:
                resp = await client.get(f"https://rdap.org/domain/{domain}")
                if resp.status_code == 200:
                    data = resp.json()
                    record = DomainRecord(domain=domain)

                    # Extract registrant info from RDAP
                    for entity in data.get("entities", []):
                        roles = entity.get("roles", [])
                        vcard = entity.get("vcardArray", [None, []])[1] if entity.get("vcardArray") else []
                        if "registrant" in roles:
                            for item in vcard:
                                if isinstance(item, list) and len(item) >= 4:
                                    if item[0] == "fn":
                                        record.registrant_name = item[3]
                                    elif item[0] == "org":
                                        record.registrant_org = item[3]
                                    elif item[0] == "email":
                                        record.registrant_email = item[3]

                    # Extract dates
                    for event in data.get("events", []):
                        action = event.get("eventAction", "")
                        event_date = event.get("eventDate", "")
                        if action == "registration":
                            record.creation_date = event_date
                        elif action == "expiration":
                            record.expiry_date = event_date

                    # Registrar
                    for entity in data.get("entities", []):
                        if "registrar" in entity.get("roles", []):
                            vcard = entity.get("vcardArray", [None, []])[1] if entity.get("vcardArray") else []
                            for item in vcard:
                                if isinstance(item, list) and len(item) >= 4 and item[0] == "fn":
                                    record.registrar = item[3]

                    # Add to profile
                    if not any(d.domain == domain for d in profile.domains):
                        profile.domains.append(record)

                    # If registrant name matches, record it
                    if record.registrant_name:
                        profile.source_records.append(
                            SourceRecord(
                                source=self.source_type,
                                field="domain_registrant",
                                value=f"{domain}: {record.registrant_name}",
                                confidence=Confidence.HIGH,
                            )
                        )

                    if record.registrant_email:
                        from digger.models import EmailAddress

                        if not any(e.email == record.registrant_email for e in profile.emails):
                            profile.emails.append(
                                EmailAddress(
                                    email=record.registrant_email,
                                    source=self.source_type,
                                )
                            )

                    self._log_found(f"WHOIS record for {domain}")

        except Exception as exc:
            self._log_error(f"WHOIS lookup failed for {domain}", exc)

    @staticmethod
    def _extract_domain(url: str) -> str | None:
        """Extract domain from a URL."""
        url = url.lower().strip()
        # Remove protocol
        for prefix in ["https://", "http://", "www."]:
            if url.startswith(prefix):
                url = url[len(prefix):]
        # Get domain
        domain = url.split("/")[0].split("?")[0]
        # Skip common platforms
        skip = {
            "github.com", "linkedin.com", "twitter.com", "x.com",
            "facebook.com", "instagram.com", "youtube.com", "medium.com",
            "reddit.com",
        }
        if domain in skip:
            return None
        if "." in domain:
            return domain
        return None
