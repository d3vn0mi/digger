"""Court records and public legal data connector."""

from __future__ import annotations

from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from digger.models import (
    Confidence,
    CourtRecord,
    DataSource,
    PersonProfile,
    SearchRequest,
    SourceRecord,
)
from digger.sources.base import BaseSource


class CourtRecordsSource(BaseSource):
    """Search public court records databases."""

    source_type = DataSource.COURT_RECORDS
    display_name = "Court Records"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        name = request.name or profile.display_name
        if not name or name == "Unknown":
            return profile

        self._log_search(name)
        profile.sources_searched.append(self.source_type)

        # Search PACER/RECAP (free public access via CourtListener)
        await self._search_courtlistener(name, profile)

        # Search via UniCourt public docket search (Google)
        await self._search_google_court_records(name, profile)

        return profile

    async def _search_courtlistener(self, name: str, profile: PersonProfile) -> None:
        """Search CourtListener (free RECAP archive of federal court records)."""
        try:
            async with self._get_client() as client:
                resp = await client.get(
                    "https://www.courtlistener.com/api/rest/v4/search/",
                    params={
                        "q": f'"{name}"',
                        "type": "r",  # RECAP dockets
                        "order_by": "score desc",
                    },
                    headers={"Accept": "application/json"},
                )
                if resp.status_code != 200:
                    return

                data = resp.json()
                for result in data.get("results", [])[:10]:
                    record = CourtRecord(
                        case_number=result.get("docketNumber"),
                        court=result.get("court"),
                        case_type=result.get("suitNature"),
                        filing_date=result.get("dateFiled"),
                        status=result.get("status"),
                        description=result.get("caseName"),
                        url=f"https://www.courtlistener.com{result.get('absolute_url', '')}",
                    )
                    profile.court_records.append(record)
                    profile.source_records.append(
                        SourceRecord(
                            source=self.source_type,
                            field="court_case",
                            value=result.get("caseName", "Unknown case"),
                            confidence=Confidence.MEDIUM,
                            url=record.url,
                        )
                    )

                if data.get("results"):
                    self._log_found(f"{len(data['results'])} court records")

        except Exception as exc:
            self._log_error("CourtListener search failed", exc)

    async def _search_google_court_records(self, name: str, profile: PersonProfile) -> None:
        """Search Google for court records from various public sources."""
        queries = [
            f'"{name}" site:courtlistener.com',
            f'"{name}" site:unicourt.com',
            f'"{name}" "case number" court filing',
        ]

        for query in queries:
            try:
                async with self._get_client() as client:
                    resp = await client.get(
                        f"https://www.google.com/search?q={quote_plus(query)}&num=5"
                    )
                    if resp.status_code != 200:
                        continue

                soup = BeautifulSoup(resp.text, "lxml")
                for g in soup.select("div.g"):
                    link_el = g.select_one("a[href]")
                    title_el = g.select_one("h3")
                    snippet_el = g.select_one("div.VwiC3b, span.aCOpRe")

                    if link_el and title_el:
                        href = link_el.get("href", "")
                        if isinstance(href, list):
                            href = href[0]
                        title = title_el.get_text(strip=True)
                        snippet = snippet_el.get_text(strip=True) if snippet_el else ""

                        profile.source_records.append(
                            SourceRecord(
                                source=self.source_type,
                                field="court_web_result",
                                value=title,
                                confidence=Confidence.LOW,
                                url=href,
                                raw_data={"snippet": snippet},
                            )
                        )

            except Exception as exc:
                self._log_error("Google court search failed", exc)
