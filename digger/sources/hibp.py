"""Have I Been Pwned connector for breach data."""

from __future__ import annotations

from digger.models import (
    Confidence,
    DataSource,
    PersonProfile,
    SearchRequest,
    SourceRecord,
)
from digger.sources.base import BaseSource


class HIBPSource(BaseSource):
    """Check Have I Been Pwned for email breach data."""

    source_type = DataSource.HAVE_I_BEEN_PWNED
    display_name = "Have I Been Pwned"
    requires_api_key = True  # HIBP v3 requires an API key

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        emails_to_check: list[str] = []

        if request.email:
            emails_to_check.append(request.email)

        for email_obj in profile.emails:
            if email_obj.email not in emails_to_check:
                emails_to_check.append(email_obj.email)

        if not emails_to_check:
            return profile

        self._log_search(", ".join(emails_to_check))
        profile.sources_searched.append(self.source_type)

        for email in emails_to_check:
            await self._check_email(email, profile)

        return profile

    async def _check_email(self, email: str, profile: PersonProfile) -> None:
        """Check if an email has been in known data breaches."""
        if not self.api_key:
            self._log_error("HIBP API key required", None)
            return

        try:
            async with self._get_client() as client:
                resp = await client.get(
                    f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}",
                    headers={
                        "hibp-api-key": self.api_key,
                        "User-Agent": "Digger-PI-Tool",
                    },
                    params={"truncateResponse": "false"},
                )

                if resp.status_code == 404:
                    # No breaches found
                    profile.source_records.append(
                        SourceRecord(
                            source=self.source_type,
                            field="breach_check",
                            value=f"{email}: No breaches found",
                            confidence=Confidence.HIGH,
                        )
                    )
                    return

                if resp.status_code == 401:
                    self._log_error("Invalid HIBP API key", None)
                    return

                if resp.status_code != 200:
                    self._log_error(f"HIBP returned {resp.status_code}", None)
                    return

                breaches = resp.json()
                breach_names = [b.get("Name", "Unknown") for b in breaches]

                # Update the email record with breach info
                email_obj = next(
                    (e for e in profile.emails if e.email == email), None
                )
                if email_obj:
                    email_obj.breaches = breach_names

                profile.source_records.append(
                    SourceRecord(
                        source=self.source_type,
                        field="breaches",
                        value=f"{email}: {len(breaches)} breaches ({', '.join(breach_names[:5])})",
                        confidence=Confidence.HIGH,
                        raw_data={"breaches": breaches},
                    )
                )

                self._log_found(f"{len(breaches)} breaches for {email}")

        except Exception as exc:
            self._log_error(f"HIBP check failed for {email}", exc)
