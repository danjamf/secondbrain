"""GitHub API-based storage reader for Lambda (read-only)."""
import base64
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from urllib.request import urlopen, Request
from urllib.error import HTTPError
import json

from .git_storage import Memory, MemoryType


@dataclass
class GitHubStorage:
    """Read-only storage that fetches memories from a GitHub repo."""

    owner: str
    repo: str
    branch: str = "main"
    token: Optional[str] = None
    _cache: dict = field(default_factory=dict)
    _cache_time: Optional[datetime] = None
    _cache_ttl_seconds: int = 60  # Cache for 1 minute

    def _api_request(self, endpoint: str) -> dict:
        """Make a GitHub API request."""
        url = f"https://api.github.com/repos/{self.owner}/{self.repo}/{endpoint}"
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "SecondBrain-Lambda",
        }
        if self.token:
            headers["Authorization"] = f"token {self.token}"

        req = Request(url, headers=headers)
        try:
            with urlopen(req, timeout=10) as response:
                return json.loads(response.read().decode())
        except HTTPError as e:
            if e.code == 404:
                return {}
            raise

    def _get_file_content(self, path: str) -> Optional[str]:
        """Get the content of a file from the repo."""
        data = self._api_request(f"contents/{path}?ref={self.branch}")
        if not data or "content" not in data:
            return None
        # GitHub returns base64-encoded content
        return base64.b64decode(data["content"]).decode("utf-8")

    def _parse_frontmatter(self, content: str) -> tuple[dict, str]:
        """Parse YAML frontmatter and markdown body from file content."""
        if not content.startswith("---"):
            return {}, content

        parts = content.split("---", 2)
        if len(parts) < 3:
            return {}, content

        frontmatter_str = parts[1].strip()
        body = parts[2].strip()

        metadata = {}
        current_key = None
        list_values = []

        for line in frontmatter_str.split("\n"):
            line = line.rstrip()
            if not line:
                continue

            if line.startswith("  - "):
                if current_key:
                    list_values.append(line[4:].strip())
                continue

            if ": [" in line:
                key, rest = line.split(": [", 1)
                values = rest.rstrip("]").split(", ")
                metadata[key.strip()] = [v.strip() for v in values if v.strip()]
                current_key = None
                continue

            if current_key and list_values:
                metadata[current_key] = list_values
                list_values = []

            if ": " in line:
                key, value = line.split(": ", 1)
                key = key.strip()
                value = value.strip()
                if value:
                    metadata[key] = value
                else:
                    current_key = key
            elif ":" in line:
                key = line.rstrip(":")
                current_key = key.strip()

        if current_key and list_values:
            metadata[current_key] = list_values

        return metadata, body

    def _parse_datetime(self, dt_str: str) -> datetime:
        """Parse an ISO datetime string."""
        dt_str = dt_str.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(dt_str)
        except ValueError:
            return datetime.now(timezone.utc)

    def _content_to_memory(self, content: str) -> Optional[Memory]:
        """Parse markdown content into a Memory object."""
        metadata, body = self._parse_frontmatter(content)

        if not metadata.get("id"):
            return None

        tags = metadata.get("tags", [])
        if isinstance(tags, str):
            tags = [tags]

        return Memory(
            id=metadata["id"],
            type=MemoryType(metadata.get("type", "fact")),
            title=metadata.get("title", "Untitled"),
            content=body,
            context=metadata.get("context"),
            source=metadata.get("source"),
            tags=tags,
            created_at=self._parse_datetime(metadata.get("created_at", "")),
            updated_at=self._parse_datetime(metadata.get("updated_at", "")),
        )

    def _is_cache_valid(self) -> bool:
        """Check if the cache is still valid."""
        if not self._cache_time:
            return False
        elapsed = (datetime.now(timezone.utc) - self._cache_time).total_seconds()
        return elapsed < self._cache_ttl_seconds

    def _refresh_cache(self):
        """Refresh the memories cache from GitHub."""
        if self._is_cache_valid():
            return

        # List files in memories directory
        data = self._api_request(f"contents/memories?ref={self.branch}")
        if not data or not isinstance(data, list):
            self._cache = {}
            self._cache_time = datetime.now(timezone.utc)
            return

        memories = {}
        for item in data:
            if item.get("type") == "file" and item["name"].endswith(".md"):
                memory_id = item["name"][:-3]  # Remove .md
                content = self._get_file_content(f"memories/{item['name']}")
                if content:
                    memory = self._content_to_memory(content)
                    if memory:
                        memories[memory.id] = memory

        self._cache = memories
        self._cache_time = datetime.now(timezone.utc)

    def list_all(self) -> list[Memory]:
        """List all memories."""
        self._refresh_cache()
        memories = list(self._cache.values())
        return sorted(memories, key=lambda m: m.created_at, reverse=True)

    def get(self, memory_id: str) -> Optional[Memory]:
        """Get a memory by ID."""
        self._refresh_cache()
        return self._cache.get(memory_id)

    def search(
        self,
        query: Optional[str] = None,
        memory_type: Optional[MemoryType] = None,
        tag: Optional[str] = None,
        source: Optional[str] = None,
        limit: int = 10,
        offset: int = 0,
    ) -> list[Memory]:
        """Search memories by text, type, or tag."""
        memories = self.list_all()

        if memory_type:
            memories = [m for m in memories if m.type == memory_type]

        if tag:
            tag_lower = tag.lower()
            memories = [m for m in memories if tag_lower in [t.lower() for t in m.tags]]

        if source:
            memories = [m for m in memories if m.source and m.source.lower() == source.lower()]

        if query:
            query_lower = query.lower()
            memories = [
                m for m in memories
                if query_lower in m.title.lower()
                or query_lower in m.content.lower()
                or (m.context and query_lower in m.context.lower())
            ]

        return memories[offset:offset + limit]

    def get_tags(self) -> list[dict]:
        """Get all tags with their usage counts."""
        tag_counts: dict[str, int] = {}
        for memory in self.list_all():
            for tag in memory.tags:
                tag_lower = tag.lower()
                tag_counts[tag_lower] = tag_counts.get(tag_lower, 0) + 1

        return sorted(
            [{"name": name, "count": count} for name, count in tag_counts.items()],
            key=lambda x: x["count"],
            reverse=True,
        )

    def get_sources(self) -> list[dict]:
        """Get all sources with their usage counts."""
        source_counts: dict[str, int] = {}
        for memory in self.list_all():
            if memory.source:
                source_counts[memory.source] = source_counts.get(memory.source, 0) + 1

        return sorted(
            [{"name": name, "count": count} for name, count in source_counts.items()],
            key=lambda x: x["count"],
            reverse=True,
        )

    def get_stats(self) -> dict:
        """Get statistics about the storage."""
        memories = self.list_all()
        by_type: dict[str, int] = {}
        for memory in memories:
            by_type[memory.type.value] = by_type.get(memory.type.value, 0) + 1

        today = datetime.now(timezone.utc).date()
        today_count = sum(1 for m in memories if m.created_at.date() == today)

        recent = memories[:5]

        return {
            "total_memories": len(memories),
            "by_type": by_type,
            "today_count": today_count,
            "recent": [{"id": m.id, "title": m.title, "type": m.type.value} for m in recent],
        }
