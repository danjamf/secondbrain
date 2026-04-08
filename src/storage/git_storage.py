"""Git-based storage for Second Brain memories using markdown files."""
import os
import re
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional


class MemoryType(str, Enum):
    CONVERSATION = "conversation"
    PROJECT_NOTE = "project_note"
    DECISION = "decision"
    FACT = "fact"


@dataclass
class Memory:
    """A single memory entry."""
    id: str
    type: MemoryType
    title: str
    content: str
    context: Optional[str] = None
    source: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type.value,
            "title": self.title,
            "content": self.content,
            "context": self.context,
            "source": self.source,
            "tags": self.tags,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class GitStorage:
    """Git-backed storage for memories as markdown files."""

    def __init__(self, repo_path: str):
        """Initialize with path to a git repository."""
        self.repo_path = Path(repo_path)
        self.memories_dir = self.repo_path / "memories"
        self.memories_dir.mkdir(parents=True, exist_ok=True)

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        """Run a git command in the repo."""
        return subprocess.run(
            ["git", *args],
            cwd=self.repo_path,
            capture_output=True,
            text=True,
        )

    def _parse_frontmatter(self, content: str) -> tuple[dict, str]:
        """Parse YAML frontmatter and markdown body from file content."""
        if not content.startswith("---"):
            return {}, content

        parts = content.split("---", 2)
        if len(parts) < 3:
            return {}, content

        frontmatter_str = parts[1].strip()
        body = parts[2].strip()

        # Simple YAML parsing (no external dependency)
        metadata = {}
        current_key = None
        list_values = []

        for line in frontmatter_str.split("\n"):
            line = line.rstrip()
            if not line:
                continue

            # Check for list item
            if line.startswith("  - "):
                if current_key:
                    list_values.append(line[4:].strip())
                continue

            # Check for inline list [item1, item2]
            if ": [" in line:
                key, rest = line.split(": [", 1)
                values = rest.rstrip("]").split(", ")
                metadata[key.strip()] = [v.strip() for v in values if v.strip()]
                current_key = None
                continue

            # Finish previous list
            if current_key and list_values:
                metadata[current_key] = list_values
                list_values = []

            # Key-value pair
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

        # Don't forget trailing list
        if current_key and list_values:
            metadata[current_key] = list_values

        return metadata, body

    def _to_frontmatter(self, memory: Memory) -> str:
        """Convert a Memory to markdown with YAML frontmatter."""
        lines = ["---"]
        lines.append(f"id: {memory.id}")
        lines.append(f"type: {memory.type.value}")
        lines.append(f"title: {memory.title}")
        if memory.source:
            lines.append(f"source: {memory.source}")
        if memory.tags:
            lines.append(f"tags: [{', '.join(memory.tags)}]")
        if memory.context:
            lines.append(f"context: {memory.context}")
        lines.append(f"created_at: {memory.created_at.isoformat()}")
        lines.append(f"updated_at: {memory.updated_at.isoformat()}")
        lines.append("---")
        lines.append("")
        lines.append(memory.content)
        return "\n".join(lines)

    def _parse_datetime(self, dt_str: str) -> datetime:
        """Parse an ISO datetime string."""
        # Handle various ISO formats
        dt_str = dt_str.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(dt_str)
        except ValueError:
            return datetime.now(timezone.utc)

    def _load_memory(self, file_path: Path) -> Optional[Memory]:
        """Load a memory from a markdown file."""
        try:
            content = file_path.read_text()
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
        except Exception:
            return None

    def _commit(self, message: str):
        """Stage all changes and commit."""
        self._git("add", "-A")
        self._git("commit", "-m", message)

    def _push(self):
        """Push to remote."""
        self._git("push")

    def pull(self):
        """Pull latest from remote."""
        self._git("pull")

    def store(self, memory: Memory, auto_commit: bool = True, auto_push: bool = True) -> Memory:
        """Store a new memory."""
        if not memory.id:
            memory.id = str(uuid.uuid4())[:8]

        file_path = self.memories_dir / f"{memory.id}.md"
        file_path.write_text(self._to_frontmatter(memory))

        if auto_commit:
            self._commit(f"Add memory: {memory.title}")
            if auto_push:
                self._push()

        return memory

    def get(self, memory_id: str) -> Optional[Memory]:
        """Get a memory by ID."""
        file_path = self.memories_dir / f"{memory_id}.md"
        if not file_path.exists():
            return None
        return self._load_memory(file_path)

    def update(self, memory_id: str, updates: dict, auto_commit: bool = True, auto_push: bool = True) -> Optional[Memory]:
        """Update an existing memory."""
        memory = self.get(memory_id)
        if not memory:
            return None

        if "title" in updates:
            memory.title = updates["title"]
        if "content" in updates:
            memory.content = updates["content"]
        if "context" in updates:
            memory.context = updates["context"]
        if "tags" in updates:
            memory.tags = updates["tags"]

        memory.updated_at = datetime.now(timezone.utc)

        file_path = self.memories_dir / f"{memory_id}.md"
        file_path.write_text(self._to_frontmatter(memory))

        if auto_commit:
            self._commit(f"Update memory: {memory.title}")
            if auto_push:
                self._push()

        return memory

    def delete(self, memory_id: str, auto_commit: bool = True, auto_push: bool = True) -> Optional[Memory]:
        """Delete a memory."""
        memory = self.get(memory_id)
        if not memory:
            return None

        file_path = self.memories_dir / f"{memory_id}.md"
        file_path.unlink()

        if auto_commit:
            self._commit(f"Delete memory: {memory.title}")
            if auto_push:
                self._push()

        return memory

    def list_all(self) -> list[Memory]:
        """List all memories."""
        memories = []
        for file_path in self.memories_dir.glob("*.md"):
            memory = self._load_memory(file_path)
            if memory:
                memories.append(memory)
        return sorted(memories, key=lambda m: m.created_at, reverse=True)

    def search(
        self,
        query: Optional[str] = None,
        memory_type: Optional[MemoryType] = None,
        tag: Optional[str] = None,
        limit: int = 10,
    ) -> list[Memory]:
        """Search memories by text, type, or tag."""
        memories = self.list_all()

        if memory_type:
            memories = [m for m in memories if m.type == memory_type]

        if tag:
            tag_lower = tag.lower()
            memories = [m for m in memories if tag_lower in [t.lower() for t in m.tags]]

        if query:
            query_lower = query.lower()
            memories = [
                m for m in memories
                if query_lower in m.title.lower()
                or query_lower in m.content.lower()
                or (m.context and query_lower in m.context.lower())
            ]

        return memories[:limit]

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

    def get_stats(self) -> dict:
        """Get statistics about the storage."""
        memories = self.list_all()
        by_type: dict[str, int] = {}
        for memory in memories:
            by_type[memory.type.value] = by_type.get(memory.type.value, 0) + 1

        return {
            "total_memories": len(memories),
            "by_type": by_type,
        }
