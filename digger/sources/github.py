"""GitHub API connector for developer profile information."""

from __future__ import annotations

from digger.models import (
    Confidence,
    DataSource,
    EmailAddress,
    PersonProfile,
    SearchRequest,
    SocialProfile,
    SourceRecord,
)
from digger.sources.base import BaseSource


class GitHubSource(BaseSource):
    """Search GitHub for user profiles and public activity."""

    source_type = DataSource.GITHUB
    display_name = "GitHub"

    async def search(self, request: SearchRequest, profile: PersonProfile) -> PersonProfile:
        username = request.username
        name = request.name or profile.display_name

        self._log_search(username or name or "unknown")
        profile.sources_searched.append(self.source_type)

        # If we have a username, look them up directly
        if username:
            await self._lookup_user(username, profile)
        # Otherwise search by name
        elif name and name != "Unknown":
            users = await self._search_users(name)
            for user in users[:3]:  # Top 3 matches
                await self._lookup_user(user, profile)

        # Also check if we found a GitHub username via Google
        gh_profiles = [s for s in profile.social_profiles if s.platform == "GitHub"]
        for gh in gh_profiles:
            if gh.username and not gh.bio:
                await self._lookup_user(gh.username, profile)

        return profile

    async def _search_users(self, query: str) -> list[str]:
        """Search GitHub users API and return usernames."""
        usernames: list[str] = []
        headers = {"Accept": "application/vnd.github+json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            async with self._get_client() as client:
                resp = await client.get(
                    "https://api.github.com/search/users",
                    params={"q": query, "per_page": 5},
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
                for item in data.get("items", []):
                    login = item.get("login")
                    if login:
                        usernames.append(login)
        except Exception as exc:
            self._log_error("GitHub user search failed", exc)

        return usernames

    async def _lookup_user(self, username: str, profile: PersonProfile) -> None:
        """Fetch full profile for a GitHub user."""
        headers = {"Accept": "application/vnd.github+json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            async with self._get_client() as client:
                resp = await client.get(
                    f"https://api.github.com/users/{username}",
                    headers=headers,
                )
                if resp.status_code == 404:
                    return
                resp.raise_for_status()
                data = resp.json()

            # Update or create social profile
            existing = next(
                (s for s in profile.social_profiles if s.platform == "GitHub" and s.username == username),
                None,
            )
            if existing:
                existing.display_name = data.get("name")
                existing.bio = data.get("bio")
                existing.followers = data.get("followers")
                existing.following = data.get("following")
                existing.posts_count = data.get("public_repos")
                existing.joined_date = data.get("created_at")
                existing.profile_image_url = data.get("avatar_url")
            else:
                profile.social_profiles.append(
                    SocialProfile(
                        platform="GitHub",
                        username=username,
                        url=data.get("html_url"),
                        display_name=data.get("name"),
                        bio=data.get("bio"),
                        followers=data.get("followers"),
                        following=data.get("following"),
                        posts_count=data.get("public_repos"),
                        joined_date=data.get("created_at"),
                        profile_image_url=data.get("avatar_url"),
                        source=self.source_type,
                    )
                )

            # Extract email if public
            email = data.get("email")
            if email and not any(e.email == email for e in profile.emails):
                profile.emails.append(
                    EmailAddress(email=email, verified=True, source=self.source_type)
                )

            # Extract location
            location = data.get("location")
            if location:
                profile.source_records.append(
                    SourceRecord(
                        source=self.source_type,
                        field="location",
                        value=location,
                        confidence=Confidence.MEDIUM,
                        url=data.get("html_url"),
                    )
                )

            # Extract blog/website
            blog = data.get("blog")
            if blog:
                if not blog.startswith("http"):
                    blog = f"https://{blog}"
                if blog not in profile.websites:
                    profile.websites.append(blog)

            # Company
            company = data.get("company")
            if company:
                from digger.models import Employment

                comp_name = company.lstrip("@")
                if not any(e.company == comp_name for e in profile.employment):
                    profile.employment.append(
                        Employment(
                            company=comp_name,
                            current=True,
                            source=self.source_type,
                        )
                    )

            # Name
            gh_name = data.get("name")
            if gh_name and not profile.full_name:
                profile.full_name = gh_name

            # Fetch public events for email extraction
            await self._extract_emails_from_events(client, username, headers, profile)

            self._log_found(f"GitHub profile: {username}")

        except Exception as exc:
            self._log_error(f"GitHub lookup failed for {username}", exc)

    async def _extract_emails_from_events(
        self,
        client: object,
        username: str,
        headers: dict[str, str],
        profile: PersonProfile,
    ) -> None:
        """Try to extract emails from public push events."""
        import httpx as _httpx

        try:
            if not isinstance(client, _httpx.AsyncClient):
                return
            resp = await client.get(
                f"https://api.github.com/users/{username}/events/public",
                params={"per_page": 30},
                headers=headers,
            )
            if resp.status_code != 200:
                return

            for event in resp.json():
                if event.get("type") == "PushEvent":
                    for commit in event.get("payload", {}).get("commits", []):
                        author = commit.get("author", {})
                        email = author.get("email", "")
                        if (
                            email
                            and "@" in email
                            and "noreply" not in email
                            and not any(e.email == email for e in profile.emails)
                        ):
                            profile.emails.append(
                                EmailAddress(
                                    email=email,
                                    verified=False,
                                    source=self.source_type,
                                )
                            )
        except Exception:
            pass  # Non-critical
