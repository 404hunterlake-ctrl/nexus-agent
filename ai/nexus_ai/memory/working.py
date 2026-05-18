"""Working Memory — Current session scratchpad.

Working memory holds the immediate context for the current agent session:
conversation turns, intermediate reasoning steps, and temporary data.
It is a bounded, in-memory store that is cleared between sessions.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional

from nexus_ai.config import get_config


@dataclass
class MemoryEntry:
    """A single entry in working memory.

    Attributes:
        key: Unique identifier for this entry.
        content: The stored content (any serializable type).
        entry_type: Categorization (e.g., 'message', 'observation', 'action').
        timestamp: When the entry was created (Unix timestamp).
        metadata: Optional additional metadata.
    """

    key: str
    content: Any
    entry_type: str = "general"
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


class WorkingMemory:
    """Bounded in-memory store for current session context.

    Holds conversation turns, intermediate results, and temporary data
    for the active agent session. Entries are ordered by insertion time
    and pruned when the maximum capacity is exceeded.

    Args:
        max_entries: Maximum number of entries to retain.
            Oldest entries are evicted when the limit is exceeded.

    Usage:
        mem = WorkingMemory(max_entries=100)
        mem.store("msg_1", {"role": "user", "content": "Hello"})
        mem.store("msg_2", {"role": "assistant", "content": "Hi there!"})
        context = mem.get_recent(5)
    """

    def __init__(self, max_entries: Optional[int] = None) -> None:
        self._max_entries = max_entries or get_config().memory.working_max_entries
        self._entries: dict[str, MemoryEntry] = {}
        self._insertion_order: list[str] = []

    def store(self, key: str, content: Any, entry_type: str = "general", metadata: Optional[dict[str, Any]] = None) -> None:
        """Store an entry in working memory.

        If an entry with the same key exists, it is overwritten.
        If the store is at capacity, the oldest entry is evicted.

        Args:
            key: Unique identifier for the entry.
            content: The content to store.
            entry_type: Category of the entry.
            metadata: Optional additional metadata.
        """
        # If overwriting, remove old insertion order entry
        if key in self._entries:
            self._insertion_order.remove(key)

        # Evict oldest if at capacity
        while len(self._entries) >= self._max_entries and self._insertion_order:
            oldest_key = self._insertion_order.pop(0)
            self._entries.pop(oldest_key, None)

        entry = MemoryEntry(
            key=key,
            content=content,
            entry_type=entry_type,
            metadata=metadata or {},
        )
        self._entries[key] = entry
        self._insertion_order.append(key)

    def retrieve(self, key: str) -> Optional[Any]:
        """Retrieve the content of an entry by key.

        Args:
            key: The key to look up.

        Returns:
            The stored content, or None if not found.
        """
        entry = self._entries.get(key)
        return entry.content if entry else None

    def get_entry(self, key: str) -> Optional[MemoryEntry]:
        """Retrieve the full MemoryEntry object by key.

        Args:
            key: The key to look up.

        Returns:
            The MemoryEntry, or None if not found.
        """
        return self._entries.get(key)

    def delete(self, key: str) -> bool:
        """Delete an entry from working memory.

        Args:
            key: The key to delete.

        Returns:
            True if the entry was found and deleted, False otherwise.
        """
        if key in self._entries:
            del self._entries[key]
            self._insertion_order.remove(key)
            return True
        return False

    def get_recent(self, count: int = 10, entry_type: Optional[str] = None) -> list[MemoryEntry]:
        """Get the most recent entries, optionally filtered by type.

        Args:
            count: Maximum number of entries to return.
            entry_type: If specified, only return entries of this type.

        Returns:
            List of MemoryEntry objects, most recent last.
        """
        entries = [self._entries[k] for k in self._insertion_order if k in self._entries]
        if entry_type:
            entries = [e for e in entries if e.entry_type == entry_type]
        return entries[-count:]

    def search(self, query: str, limit: int = 10) -> list[MemoryEntry]:
        """Simple text search across memory entries.

        Performs a case-insensitive substring match on the string
        representation of each entry's content.

        Args:
            query: The search query string.
            limit: Maximum number of results.

        Returns:
            List of matching MemoryEntry objects.
        """
        query_lower = query.lower()
        results: list[MemoryEntry] = []
        for key in reversed(self._insertion_order):
            entry = self._entries.get(key)
            if entry is None:
                continue
            content_str = str(entry.content).lower()
            if query_lower in content_str:
                results.append(entry)
                if len(results) >= limit:
                    break
        return results

    def to_messages(self, count: int = 20) -> list[dict[str, str]]:
        """Convert message-type entries to OpenAI message format.

        Useful for constructing the messages array for an LLM call.

        Args:
            count: Maximum number of messages to include.

        Returns:
            List of dicts with 'role' and 'content' keys.
        """
        messages: list[dict[str, str]] = []
        message_entries = self.get_recent(count, entry_type="message")
        for entry in message_entries:
            content = entry.content
            if isinstance(content, dict) and "role" in content and "content" in content:
                messages.append({"role": content["role"], "content": content["content"]})
            elif isinstance(content, str):
                messages.append({"role": "user", "content": content})
        return messages

    def clear(self) -> None:
        """Clear all entries from working memory."""
        self._entries.clear()
        self._insertion_order.clear()

    @property
    def size(self) -> int:
        """Return the number of entries in working memory."""
        return len(self._entries)

    def summary(self) -> dict[str, Any]:
        """Return a summary of working memory state."""
        type_counts: dict[str, int] = {}
        for entry in self._entries.values():
            type_counts[entry.entry_type] = type_counts.get(entry.entry_type, 0) + 1
        return {
            "total_entries": self.size,
            "max_entries": self._max_entries,
            "type_counts": type_counts,
        }
