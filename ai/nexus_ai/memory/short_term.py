"""Short-Term Memory — Conversation summaries and recent context.

Short-term memory stores summaries of recent conversations and key
context points. Unlike working memory (which holds raw data for the
current session), short-term memory holds compressed/summarized
information that persists across multiple interactions within a
reasonable time window (hours to days).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional

from nexus_ai.config import get_config


@dataclass
class SummaryEntry:
    """A summarized memory entry.

    Attributes:
        id: Unique identifier for this summary.
        conversation_id: The conversation this summary belongs to.
        content: The summary text.
        key_points: Extracted key points from the original content.
        importance: Importance score (0.0-1.0) for retention priority.
        created_at: Unix timestamp when the summary was created.
        last_accessed: Unix timestamp when the summary was last accessed.
        access_count: Number of times this summary has been retrieved.
    """

    id: str
    conversation_id: str
    content: str
    key_points: list[str] = field(default_factory=list)
    importance: float = 0.5
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 0


class ShortTermMemory:
    """Time-bounded memory for conversation summaries.

    Stores compressed summaries of recent interactions. Entries are
    automatically expired after a configurable time period. When the
    maximum capacity is reached, the least important and oldest entries
    are evicted first.

    Args:
        max_summaries: Maximum number of summaries to retain.
        max_age_hours: Maximum age of summaries in hours before expiration.

    Usage:
        stm = ShortTermMemory(max_summaries=50, max_age_hours=24)
        stm.add_summary("s1", "conv_1", "User discussed Python web frameworks", 
                        key_points=["Flask vs Django"], importance=0.8)
        summaries = stm.get_relevant("web frameworks")
    """

    def __init__(
        self,
        max_summaries: Optional[int] = None,
        max_age_hours: Optional[int] = None,
    ) -> None:
        config = get_config().memory
        self._max_summaries = max_summaries or config.short_term_max_summaries
        self._max_age_hours = max_age_hours or config.short_term_max_age_hours
        self._entries: dict[str, SummaryEntry] = {}

    def add_summary(
        self,
        summary_id: str,
        conversation_id: str,
        content: str,
        key_points: Optional[list[str]] = None,
        importance: float = 0.5,
    ) -> None:
        """Add a new summary entry.

        If a summary with the same ID exists, it is replaced.
        If at capacity, the least important + oldest entry is evicted.

        Args:
            summary_id: Unique identifier for the summary.
            conversation_id: The conversation this summary belongs to.
            content: The summary text.
            key_points: Extracted key points.
            importance: Importance score (0.0-1.0).
        """
        self._expire_old()

        if len(self._entries) >= self._max_summaries and summary_id not in self._entries:
            self._evict_one()

        entry = SummaryEntry(
            id=summary_id,
            conversation_id=conversation_id,
            content=content,
            key_points=key_points or [],
            importance=importance,
        )
        self._entries[summary_id] = entry

    def get(self, summary_id: str) -> Optional[SummaryEntry]:
        """Retrieve a summary by ID.

        Updates the access count and last_accessed timestamp.

        Args:
            summary_id: The ID to look up.

        Returns:
            The SummaryEntry, or None if not found.
        """
        entry = self._entries.get(summary_id)
        if entry:
            entry.access_count += 1
            entry.last_accessed = time.time()
        return entry

    def get_by_conversation(self, conversation_id: str) -> list[SummaryEntry]:
        """Get all summaries for a specific conversation.

        Args:
            conversation_id: The conversation ID to filter by.

        Returns:
            List of SummaryEntry objects, sorted by creation time.
        """
        results = [
            e for e in self._entries.values()
            if e.conversation_id == conversation_id
        ]
        results.sort(key=lambda e: e.created_at)
        return results

    def get_relevant(self, query: str, limit: int = 5) -> list[SummaryEntry]:
        """Find summaries relevant to a query using simple keyword matching.

        Args:
            query: The search query.
            limit: Maximum number of results.

        Returns:
            List of relevant SummaryEntry objects, ranked by relevance.
        """
        self._expire_old()
        query_terms = set(query.lower().split())
        scored: list[tuple[float, SummaryEntry]] = []

        for entry in self._entries.values():
            content_terms = set(entry.content.lower().split())
            point_terms = set(" ".join(entry.key_points).lower().split())
            all_terms = content_terms | point_terms
            overlap = len(query_terms & all_terms)
            if overlap > 0:
                score = overlap * entry.importance
                scored.append((score, entry))

        scored.sort(key=lambda x: -x[0])
        results = [entry for _, entry in scored[:limit]]

        # Update access stats
        for entry in results:
            entry.access_count += 1
            entry.last_accessed = time.time()

        return results

    def get_recent(self, count: int = 10) -> list[SummaryEntry]:
        """Get the most recently created summaries.

        Args:
            count: Maximum number of summaries.

        Returns:
            List of SummaryEntry objects, most recent first.
        """
        self._expire_old()
        entries = sorted(self._entries.values(), key=lambda e: -e.created_at)
        return entries[:count]

    def delete(self, summary_id: str) -> bool:
        """Delete a summary.

        Args:
            summary_id: The ID to delete.

        Returns:
            True if found and deleted, False otherwise.
        """
        return self._entries.pop(summary_id, None) is not None

    def clear(self) -> None:
        """Clear all summaries."""
        self._entries.clear()

    @property
    def size(self) -> int:
        """Number of summaries currently stored."""
        return len(self._entries)

    def _expire_old(self) -> None:
        """Remove summaries that have exceeded the maximum age."""
        cutoff = time.time() - (self._max_age_hours * 3600)
        expired_keys = [
            sid for sid, entry in self._entries.items()
            if entry.created_at < cutoff
        ]
        for key in expired_keys:
            del self._entries[key]

    def _evict_one(self) -> None:
        """Evict the lowest-priority entry to make room.

        Priority is calculated as: importance * recency_factor / access_count.
        The entry with the lowest composite score is evicted.
        """
        if not self._entries:
            return

        now = time.time()
        worst_key: Optional[str] = None
        worst_score = float("inf")

        for sid, entry in self._entries.items():
            recency = 1.0 / (1.0 + (now - entry.created_at) / 3600.0)
            access_bonus = 1.0 / (1.0 + entry.access_count * 0.1)
            score = entry.importance * recency * access_bonus
            if score < worst_score:
                worst_score = score
                worst_key = sid

        if worst_key:
            del self._entries[worst_key]

    def summary(self) -> dict[str, Any]:
        """Return a summary of short-term memory state."""
        return {
            "total_summaries": self.size,
            "max_summaries": self._max_summaries,
            "max_age_hours": self._max_age_hours,
        }
