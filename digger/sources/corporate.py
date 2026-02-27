"""Corporate records connectors (OpenCorporates, SEC EDGAR)."""

from __future__ import annotations

from digger.models import (
    Confidence,
    CorporateRecord,
    DataSource,
    PersonProfile,
    SearchRequest,
    SourceRecord,
)
from digger.sources.base import BaseSource


class OpenCorporatesSource(BaseSource):
    """Search OpenCorporates for company officer/director records."""

    source_type = DataSource.OPENCORPORATES
    display_name = "OpenCorporates"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        name = request.name or profile.display_name
        if not name or name == "Unknown":
            return profile

        self._log_search(name)
        profile.sources_searched.append(self.source_type)

        await self._search_officers(name, profile)

        return profile

    async def _search_officers(self, name: str, profile: PersonProfile) -> None:
        """Search OpenCorporates officers API."""
        try:
            params: dict[str, str] = {"q": name, "per_page": "10"}
            if self.api_key:
                params["api_token"] = self.api_key

            async with self._get_client() as client:
                resp = await client.get(
                    "https://api.opencorporates.com/v0.4/officers/search",
                    params=params,
                )
                if resp.status_code != 200:
                    self._log_error(f"OpenCorporates returned {resp.status_code}", None)
                    return

                data = resp.json()
                results = data.get("results", {}).get("officers", [])

                for item in results:
                    officer = item.get("officer", {})
                    company = officer.get("company", {})

                    record = CorporateRecord(
                        company_name=company.get("name", "Unknown"),
                        role=officer.get("position"),
                        company_number=company.get("company_number"),
                        jurisdiction=company.get("jurisdiction_code"),
                        status=company.get("current_status"),
                        incorporation_date=company.get("incorporation_date"),
                        url=company.get("opencorporates_url"),
                        source=self.source_type,
                    )

                    if not any(
                        c.company_name == record.company_name and c.role == record.role
                        for c in profile.corporate_records
                    ):
                        profile.corporate_records.append(record)

                    profile.source_records.append(
                        SourceRecord(
                            source=self.source_type,
                            field="corporate_officer",
                            value=f"{officer.get('name', '')} - {record.role} at {record.company_name}",
                            confidence=Confidence.HIGH,
                            url=record.url,
                        )
                    )

                if results:
                    self._log_found(f"{len(results)} corporate records")

        except Exception as exc:
            self._log_error("OpenCorporates search failed", exc)


class SECEdgarSource(BaseSource):
    """Search SEC EDGAR for public company filings."""

    source_type = DataSource.SEC_EDGAR
    display_name = "SEC EDGAR"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        name = request.name or profile.display_name
        if not name or name == "Unknown":
            return profile

        self._log_search(name)
        profile.sources_searched.append(self.source_type)

        await self._search_filings(name, profile)

        return profile

    async def _search_filings(self, name: str, profile: PersonProfile) -> None:
        """Search SEC EDGAR full-text search API."""
        try:
            async with self._get_client() as client:
                resp = await client.get(
                    "https://efts.sec.gov/LATEST/search-index",
                    params={
                        "q": f'"{name}"',
                        "dateRange": "custom",
                        "startdt": "2000-01-01",
                        "forms": "4,SC 13D,SC 13G,DEF 14A",
                    },
                    headers={
                        "User-Agent": "Digger/0.1 (Private Investigation Tool)",
                        "Accept": "application/json",
                    },
                )

                # Also try the EDGAR company search
                resp2 = await client.get(
                    "https://www.sec.gov/cgi-bin/browse-edgar",
                    params={
                        "company": name,
                        "CIK": "",
                        "type": "",
                        "dateb": "",
                        "owner": "include",
                        "count": "10",
                        "search_text": "",
                        "action": "getcompany",
                        "output": "atom",
                    },
                    headers={
                        "User-Agent": "Digger/0.1 (Private Investigation Tool)",
                    },
                )

                if resp2.status_code == 200:
                    from bs4 import BeautifulSoup

                    soup = BeautifulSoup(resp2.text, "lxml")
                    entries = soup.find_all("entry")
                    for entry in entries[:10]:
                        title_el = entry.find("title")
                        link_el = entry.find("link")
                        summary_el = entry.find("summary")

                        if title_el:
                            company_name = title_el.get_text(strip=True)
                            url = ""
                            if link_el:
                                url = link_el.get("href", "")
                                if isinstance(url, list):
                                    url = url[0]

                            record = CorporateRecord(
                                company_name=company_name,
                                url=url,
                                source=self.source_type,
                            )
                            if not any(
                                c.company_name == company_name
                                for c in profile.corporate_records
                            ):
                                profile.corporate_records.append(record)

                            profile.source_records.append(
                                SourceRecord(
                                    source=self.source_type,
                                    field="sec_filing",
                                    value=company_name,
                                    confidence=Confidence.MEDIUM,
                                    url=url,
                                )
                            )

                    if entries:
                        self._log_found(f"{len(entries)} SEC filings")

        except Exception as exc:
            self._log_error("SEC EDGAR search failed", exc)
