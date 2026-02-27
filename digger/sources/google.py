"""Google search connector for gathering public web presence."""

from __future__ import annotations

from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from digger.models import (
    Confidence,
    DataSource,
    PersonProfile,
    SearchRequest,
    SourceRecord,
)
from digger.sources.base import BaseSource


class GoogleSource(BaseSource):
    """Search Google for publicly available information about a person."""

    source_type = DataSource.GOOGLE
    display_name = "Google Search"

    # Targeted dork queries for different data types
    DORK_TEMPLATES: list[str] = [
        '"{name}"',
        '"{name}" site:linkedin.com',
        '"{name}" site:twitter.com OR site:x.com',
        '"{name}" site:facebook.com',
        '"{name}" email OR contact',
        '"{name}" resume OR CV',
    ]

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        name = request.name or profile.display_name
        if not name or name == "Unknown":
            return profile

        self._log_search(name)
        profile.sources_searched.append(self.source_type)

        results = await self._scrape_google(name)

        for result in results:
            profile.source_records.append(
                SourceRecord(
                    source=self.source_type,
                    field="web_result",
                    value=result["title"],
                    confidence=Confidence.MEDIUM,
                    url=result.get("url"),
                )
            )

            url = result.get("url", "")

            # Extract social profile links from Google results
            if "linkedin.com/in/" in url:
                self._extract_linkedin_hint(url, result, profile)
            elif "twitter.com/" in url or "x.com/" in url:
                self._extract_twitter_hint(url, result, profile)
            elif "facebook.com/" in url:
                self._extract_facebook_hint(url, result, profile)
            elif "github.com/" in url:
                self._extract_github_hint(url, result, profile)

            # Extract websites
            if url and url not in profile.websites:
                profile.websites.append(url)

        return profile

    async def _scrape_google(self, query: str) -> list[dict[str, str]]:
        """Scrape Google search results page."""
        results: list[dict[str, str]] = []
        encoded = quote_plus(query)
        url = f"https://www.google.com/search?q={encoded}&num=20"

        try:
            async with self._get_client() as client:
                resp = await client.get(url)
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")

            # Parse search result blocks
            for g in soup.select("div.g"):
                link_el = g.select_one("a[href]")
                title_el = g.select_one("h3")
                snippet_el = g.select_one("div.VwiC3b, span.aCOpRe")

                if link_el and title_el:
                    href = link_el.get("href", "")
                    if isinstance(href, list):
                        href = href[0]
                    results.append({
                        "title": title_el.get_text(strip=True),
                        "url": href,
                        "snippet": snippet_el.get_text(strip=True) if snippet_el else "",
                    })

            self._log_found(f"{len(results)} web results")

        except Exception as exc:
            self._log_error("Google search failed", exc)

        return results

    def _extract_linkedin_hint(
        self, url: str, result: dict[str, str], profile: PersonProfile
    ) -> None:
        from digger.models import SocialProfile

        # Avoid duplicates
        if any(s.platform == "LinkedIn" for s in profile.social_profiles):
            return
        username = url.split("linkedin.com/in/")[-1].strip("/").split("?")[0]
        profile.social_profiles.append(
            SocialProfile(
                platform="LinkedIn",
                username=username,
                url=url,
                display_name=result.get("title", "").replace(" | LinkedIn", "").strip(),
                source=self.source_type,
            )
        )
        self._log_found(f"LinkedIn profile: {username}")

    def _extract_twitter_hint(
        self, url: str, result: dict[str, str], profile: PersonProfile
    ) -> None:
        from digger.models import SocialProfile

        if any(s.platform == "Twitter/X" for s in profile.social_profiles):
            return
        for base in ["twitter.com/", "x.com/"]:
            if base in url:
                username = url.split(base)[-1].strip("/").split("?")[0]
                break
        else:
            return
        profile.social_profiles.append(
            SocialProfile(
                platform="Twitter/X",
                username=username,
                url=url,
                source=self.source_type,
            )
        )
        self._log_found(f"Twitter/X profile: {username}")

    def _extract_facebook_hint(
        self, url: str, result: dict[str, str], profile: PersonProfile
    ) -> None:
        from digger.models import SocialProfile

        if any(s.platform == "Facebook" for s in profile.social_profiles):
            return
        username = url.split("facebook.com/")[-1].strip("/").split("?")[0]
        profile.social_profiles.append(
            SocialProfile(
                platform="Facebook",
                username=username,
                url=url,
                source=self.source_type,
            )
        )

    def _extract_github_hint(
        self, url: str, result: dict[str, str], profile: PersonProfile
    ) -> None:
        from digger.models import SocialProfile

        if any(s.platform == "GitHub" for s in profile.social_profiles):
            return
        parts = url.split("github.com/")[-1].strip("/").split("/")
        if parts and parts[0]:
            username = parts[0]
            profile.social_profiles.append(
                SocialProfile(
                    platform="GitHub",
                    username=username,
                    url=f"https://github.com/{username}",
                    source=self.source_type,
                )
            )
