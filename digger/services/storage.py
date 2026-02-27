"""Profile storage using SQLite for persistence."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import aiosqlite

from digger.models import PersonProfile

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    full_name TEXT,
    search_query TEXT,
    data JSON NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_profiles_name ON profiles(full_name);
CREATE INDEX IF NOT EXISTS idx_profiles_search ON profiles(search_query);
"""


class ProfileStorage:
    """Persistent storage for person profiles."""

    def __init__(self, db_path: Path):
        self.db_path = db_path

    async def _get_db(self) -> aiosqlite.Connection:
        db = await aiosqlite.connect(str(self.db_path))
        db.row_factory = aiosqlite.Row
        await db.executescript(CREATE_TABLE_SQL)
        return db

    async def save(self, profile: PersonProfile) -> str:
        """Save or update a profile. Returns the profile ID."""
        db = await self._get_db()
        try:
            await db.execute(
                """INSERT OR REPLACE INTO profiles (id, full_name, search_query, data, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    profile.id,
                    profile.display_name,
                    profile.search_query,
                    profile.to_json(),
                    profile.created_at.isoformat(),
                    profile.updated_at.isoformat(),
                ),
            )
            await db.commit()
            return profile.id
        finally:
            await db.close()

    async def get(self, profile_id: str) -> PersonProfile | None:
        """Retrieve a profile by ID."""
        db = await self._get_db()
        try:
            cursor = await db.execute(
                "SELECT data FROM profiles WHERE id = ?", (profile_id,)
            )
            row = await cursor.fetchone()
            if row:
                return PersonProfile.model_validate_json(row[0])
            return None
        finally:
            await db.close()

    async def search(self, query: str) -> list[PersonProfile]:
        """Search profiles by name or search query."""
        db = await self._get_db()
        try:
            cursor = await db.execute(
                """SELECT data FROM profiles
                   WHERE full_name LIKE ? OR search_query LIKE ?
                   ORDER BY updated_at DESC""",
                (f"%{query}%", f"%{query}%"),
            )
            rows = await cursor.fetchall()
            return [PersonProfile.model_validate_json(row[0]) for row in rows]
        finally:
            await db.close()

    async def list_all(self, limit: int = 50, offset: int = 0) -> list[PersonProfile]:
        """List all profiles."""
        db = await self._get_db()
        try:
            cursor = await db.execute(
                "SELECT data FROM profiles ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
            rows = await cursor.fetchall()
            return [PersonProfile.model_validate_json(row[0]) for row in rows]
        finally:
            await db.close()

    async def delete(self, profile_id: str) -> bool:
        """Delete a profile."""
        db = await self._get_db()
        try:
            cursor = await db.execute(
                "DELETE FROM profiles WHERE id = ?", (profile_id,)
            )
            await db.commit()
            return cursor.rowcount > 0
        finally:
            await db.close()

    async def count(self) -> int:
        """Count total profiles."""
        db = await self._get_db()
        try:
            cursor = await db.execute("SELECT COUNT(*) FROM profiles")
            row = await cursor.fetchone()
            return row[0] if row else 0
        finally:
            await db.close()
