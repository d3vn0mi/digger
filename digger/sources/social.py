"""Social media platform connectors (Twitter/X, LinkedIn, Facebook)."""

from __future__ import annotations

from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from digger.models import (
    Confidence,
    DataSource,
    Employment,
    Education,
    PersonProfile,
    SearchRequest,
    SocialProfile,
    SourceRecord,
)
from digger.sources.base import BaseSource


class TwitterSource(BaseSource):
    """Search Twitter/X for user profiles (public scraping)."""

    source_type = DataSource.TWITTER
    display_name = "Twitter/X"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        username = request.username
        name = request.name or profile.display_name

        self._log_search(username or name or "unknown")
        profile.sources_searched.append(self.source_type)

        # Check if we already found a Twitter profile via Google
        existing = next(
            (s for s in profile.social_profiles if s.platform == "Twitter/X"), None
        )
        target_username = username or (existing.username if existing else None)

        if target_username:
            await self._scrape_profile(target_username, profile)
        elif name and name != "Unknown":
            # Try to find via Nitter (public Twitter frontend)
            await self._search_by_name(name, profile)

        return profile

    async def _scrape_profile(self, username: str, profile: PersonProfile) -> None:
        """Attempt to scrape public Twitter profile data."""
        # Use nitter instances as they don't require auth
        nitter_instances = [
            f"https://nitter.net/{username}",
            f"https://nitter.privacydev.net/{username}",
        ]

        for url in nitter_instances:
            try:
                async with self._get_client() as client:
                    resp = await client.get(url)
                    if resp.status_code != 200:
                        continue

                soup = BeautifulSoup(resp.text, "lxml")

                display_name_el = soup.select_one(".profile-card-fullname")
                bio_el = soup.select_one(".profile-bio")
                stats = soup.select(".profile-stat-num")
                joined_el = soup.select_one(".profile-joindate span")

                existing = next(
                    (s for s in profile.social_profiles if s.platform == "Twitter/X"),
                    None,
                )
                data = {
                    "platform": "Twitter/X",
                    "username": username,
                    "url": f"https://x.com/{username}",
                    "display_name": display_name_el.get_text(strip=True) if display_name_el else None,
                    "bio": bio_el.get_text(strip=True) if bio_el else None,
                    "source": self.source_type,
                }
                if len(stats) >= 3:
                    data["posts_count"] = _parse_int(stats[0].get_text(strip=True))
                    data["following"] = _parse_int(stats[1].get_text(strip=True))
                    data["followers"] = _parse_int(stats[2].get_text(strip=True))
                if joined_el:
                    data["joined_date"] = joined_el.get_text(strip=True)

                if existing:
                    for k, v in data.items():
                        if v is not None:
                            setattr(existing, k, v)
                else:
                    profile.social_profiles.append(SocialProfile(**data))

                self._log_found(f"Twitter profile: @{username}")
                return

            except Exception as exc:
                self._log_error(f"Nitter scrape failed ({url})", exc)

    async def _search_by_name(self, name: str, profile: PersonProfile) -> None:
        """Search for a Twitter user by name using Google dork."""
        query = f'"{name}" site:twitter.com OR site:x.com'
        try:
            async with self._get_client() as client:
                resp = await client.get(
                    f"https://www.google.com/search?q={quote_plus(query)}&num=5"
                )
                if resp.status_code != 200:
                    return

            soup = BeautifulSoup(resp.text, "lxml")
            for link in soup.select("a[href]"):
                href = link.get("href", "")
                if isinstance(href, list):
                    href = href[0]
                for base in ["twitter.com/", "x.com/"]:
                    if base in href:
                        username = href.split(base)[-1].strip("/").split("?")[0].split("/")[0]
                        if username and username not in ("search", "hashtag", "i", "intent"):
                            await self._scrape_profile(username, profile)
                            return
        except Exception as exc:
            self._log_error("Twitter name search failed", exc)


class LinkedInSource(BaseSource):
    """Search LinkedIn for professional profile data (public scraping)."""

    source_type = DataSource.LINKEDIN
    display_name = "LinkedIn"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        name = request.name or profile.display_name
        self._log_search(name or "unknown")
        profile.sources_searched.append(self.source_type)

        # Check if Google already found a LinkedIn profile
        existing = next(
            (s for s in profile.social_profiles if s.platform == "LinkedIn"), None
        )

        if existing and existing.username:
            await self._scrape_profile(existing.username, profile)
        elif name and name != "Unknown":
            await self._search_by_name(name, request.company, profile)

        return profile

    async def _scrape_profile(self, username: str, profile: PersonProfile) -> None:
        """Scrape public LinkedIn profile page."""
        url = f"https://www.linkedin.com/in/{username}"
        try:
            async with self._get_client() as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    self._log_error(f"LinkedIn returned {resp.status_code}", None)
                    return

            soup = BeautifulSoup(resp.text, "lxml")

            # Public LinkedIn pages have limited data in meta tags
            title = soup.select_one("title")
            description = soup.select_one('meta[name="description"]')
            og_image = soup.select_one('meta[property="og:image"]')

            if title:
                title_text = title.get_text(strip=True)
                # Titles are usually "Name - Title - Company | LinkedIn"
                parts = title_text.replace(" | LinkedIn", "").split(" - ")
                if len(parts) >= 2:
                    existing = next(
                        (s for s in profile.social_profiles if s.platform == "LinkedIn"), None
                    )
                    if existing:
                        existing.display_name = parts[0].strip()
                    if len(parts) >= 3 and not any(
                        e.company == parts[2].strip() for e in profile.employment
                    ):
                        profile.employment.append(
                            Employment(
                                company=parts[2].strip(),
                                title=parts[1].strip(),
                                current=True,
                                source=self.source_type,
                            )
                        )

            if description:
                desc = description.get("content", "")
                if isinstance(desc, list):
                    desc = desc[0]
                if desc:
                    profile.source_records.append(
                        SourceRecord(
                            source=self.source_type,
                            field="linkedin_summary",
                            value=desc,
                            confidence=Confidence.HIGH,
                            url=url,
                        )
                    )

            if og_image:
                img_url = og_image.get("content", "")
                if isinstance(img_url, list):
                    img_url = img_url[0]
                if img_url and img_url not in profile.photo_urls:
                    profile.photo_urls.append(img_url)

            self._log_found(f"LinkedIn profile: {username}")

        except Exception as exc:
            self._log_error("LinkedIn scrape failed", exc)

    async def _search_by_name(
        self, name: str, company: str | None, profile: PersonProfile
    ) -> None:
        """Search Google for LinkedIn profiles matching the name."""
        query = f'"{name}" site:linkedin.com/in/'
        if company:
            query += f" {company}"

        try:
            async with self._get_client() as client:
                resp = await client.get(
                    f"https://www.google.com/search?q={quote_plus(query)}&num=5"
                )
                if resp.status_code != 200:
                    return

            soup = BeautifulSoup(resp.text, "lxml")
            for link in soup.select("a[href]"):
                href = link.get("href", "")
                if isinstance(href, list):
                    href = href[0]
                if "linkedin.com/in/" in href:
                    username = href.split("linkedin.com/in/")[-1].strip("/").split("?")[0]
                    if username:
                        if not any(
                            s.platform == "LinkedIn" and s.username == username
                            for s in profile.social_profiles
                        ):
                            # Find the title text from the result
                            parent_g = link.find_parent("div", class_="g")
                            title_el = parent_g.select_one("h3") if parent_g else None
                            display_name = None
                            if title_el:
                                display_name = (
                                    title_el.get_text(strip=True)
                                    .replace(" | LinkedIn", "")
                                    .replace(" - LinkedIn", "")
                                )

                            profile.social_profiles.append(
                                SocialProfile(
                                    platform="LinkedIn",
                                    username=username,
                                    url=f"https://www.linkedin.com/in/{username}",
                                    display_name=display_name,
                                    source=self.source_type,
                                )
                            )
                        await self._scrape_profile(username, profile)
                        return
        except Exception as exc:
            self._log_error("LinkedIn search failed", exc)


class FacebookSource(BaseSource):
    """Search Facebook for public profile data."""

    source_type = DataSource.FACEBOOK
    display_name = "Facebook"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        name = request.name or profile.display_name
        self._log_search(name or "unknown")
        profile.sources_searched.append(self.source_type)

        existing = next(
            (s for s in profile.social_profiles if s.platform == "Facebook"), None
        )

        if existing and existing.username:
            await self._scrape_profile(existing.username, profile)
        elif name and name != "Unknown":
            await self._search_by_name(name, profile)

        return profile

    async def _scrape_profile(self, username: str, profile: PersonProfile) -> None:
        """Scrape public Facebook page metadata."""
        url = f"https://www.facebook.com/{username}"
        try:
            async with self._get_client() as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return

            soup = BeautifulSoup(resp.text, "lxml")
            title = soup.select_one("title")
            og_image = soup.select_one('meta[property="og:image"]')
            description = soup.select_one('meta[property="og:description"]')

            existing = next(
                (s for s in profile.social_profiles if s.platform == "Facebook"), None
            )
            if existing:
                if title:
                    existing.display_name = title.get_text(strip=True).replace(" | Facebook", "")
            if og_image:
                img_url = og_image.get("content", "")
                if isinstance(img_url, list):
                    img_url = img_url[0]
                if img_url and img_url not in profile.photo_urls:
                    profile.photo_urls.append(img_url)
            if description:
                desc = description.get("content", "")
                if isinstance(desc, list):
                    desc = desc[0]
                if desc:
                    profile.source_records.append(
                        SourceRecord(
                            source=self.source_type,
                            field="facebook_about",
                            value=desc,
                            confidence=Confidence.MEDIUM,
                            url=url,
                        )
                    )

            self._log_found(f"Facebook profile: {username}")

        except Exception as exc:
            self._log_error("Facebook scrape failed", exc)

    async def _search_by_name(self, name: str, profile: PersonProfile) -> None:
        """Search for Facebook profile via Google."""
        query = f'"{name}" site:facebook.com'
        try:
            async with self._get_client() as client:
                resp = await client.get(
                    f"https://www.google.com/search?q={quote_plus(query)}&num=5"
                )
                if resp.status_code != 200:
                    return

            soup = BeautifulSoup(resp.text, "lxml")
            for link in soup.select("a[href]"):
                href = link.get("href", "")
                if isinstance(href, list):
                    href = href[0]
                if "facebook.com/" in href and "/posts/" not in href:
                    username = href.split("facebook.com/")[-1].strip("/").split("?")[0]
                    if username and username not in ("pages", "groups", "events", "marketplace"):
                        if not any(
                            s.platform == "Facebook" for s in profile.social_profiles
                        ):
                            profile.social_profiles.append(
                                SocialProfile(
                                    platform="Facebook",
                                    username=username,
                                    url=f"https://www.facebook.com/{username}",
                                    source=self.source_type,
                                )
                            )
                        await self._scrape_profile(username, profile)
                        return
        except Exception as exc:
            self._log_error("Facebook search failed", exc)


def _parse_int(text: str) -> int | None:
    """Parse a human-readable number like '1.2K' to int."""
    text = text.strip().replace(",", "")
    multipliers = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}
    for suffix, mult in multipliers.items():
        if text.upper().endswith(suffix):
            try:
                return int(float(text[:-1]) * mult)
            except ValueError:
                return None
    try:
        return int(text)
    except ValueError:
        return None
