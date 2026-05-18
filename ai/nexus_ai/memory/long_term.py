"""Long-Term Memory — Persistent facts and learned knowledge.

Long-term memory stores facts, preferences, patterns, and other knowledge
that the system has learned over time. These persist across sessions and
conversations. Facts are stored with confidence scores and are pruned
based on access patterns and confidence decay.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import FactType, MemoryFact  # noqa: E402

from nexus_ai.config import get_config


class LongTermMemory:
    """Persistent fact store with confidence-based retention.

    Stores learned facts about users, systems, and the world. Facts are
    retained based on their confidence score, access frequency, and age.
    Low-confidence, rarely-accessed facts are candidates for pruning.

    The store is designed to be backed by persistent storage (the Rust
    core's database) but operates as an in-memory cache with a write-through
    policy for durability.

    Args:
        max_facts: Maximum number of facts to retain in memory.
        confidence_threshold: Minimum confidence for a fact to be considered reliable.

    Usage:
        ltm = LongTermMemory()
        ltm.store_fact("pref_dark_mode", FactType.PREFERENCE, "User prefers dark mode", 0.95)
        facts = ltm.retrieve_relevant("dark mode")
    """

    def __init__(
        self,
        max_facts: Optional[int] = None,
        confidence_threshold: Optional[float] = None,
    ) -> None:
        config = get_config().memory
        self._max_facts = max_facts or config.long_term_max_facts
        self._confidence_threshold = confidence_threshold or config.long_term_confidence_threshold
        self._facts: dict[str, MemoryFact] = {}

    def store_fact(
        self,
        fact_id: str,
        fact_type: FactType,
        content: str,
        confidence: float = 0.8,
        source_conversation_id: str = "",
    ) -> MemoryFact:
        """Store a new fact or update an existing one.

        If a fact with the same ID exists and the new confidence is higher,
        the fact is updated. If the existing confidence is higher, the
        content is merged but the existing confidence is preserved.

        Args:
            fact_id: Unique identifier for the fact.
            fact_type: Category of the fact.
            content: The fact content text.
            confidence: Confidence score (0.0-1.0).
            source_conversation_id: Conversation where this fact was learned.

        Returns:
            The stored MemoryFact.
        """
        existing = self._facts.get(fact_id)

        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        if existing and existing.confidence >= confidence:
            # Update access count but don't overwrite higher-confidence content
            existing.access_count += 1
            existing.last_accessed = now_iso
            return existing

        fact = MemoryFact(
            id=fact_id,
            factType=fact_type,
            content=content,
            confidence=confidence,
            accessCount=existing.access_count if existing else 0,
            createdAt=existing.created_at if existing else now_iso,
            lastAccessed=now_iso,
            sourceConversationId=source_conversation_id,
        )
        self._facts[fact_id] = fact

        # Prune if over capacity
        if len(self._facts) > self._max_facts:
            self._prune()

        return fact

    def retrieve(self, fact_id: str) -> Optional[MemoryFact]:
        """Retrieve a fact by ID.

        Increments the access count on retrieval.

        Args:
            fact_id: The fact ID to look up.

        Returns:
            The MemoryFact, or None if not found.
        """
        fact = self._facts.get(fact_id)
        if fact:
            fact.access_count += 1
            fact.last_accessed = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return fact

    def retrieve_relevant(
        self,
        query: str,
        fact_type: Optional[FactType] = None,
        limit: int = 10,
        min_confidence: Optional[float] = None,
    ) -> list[MemoryFact]:
        """Find facts relevant to a query using keyword matching.

        Args:
            query: The search query.
            fact_type: Optional filter by fact type.
            limit: Maximum number of results.
            min_confidence: Minimum confidence threshold for results.

        Returns:
            List of relevant MemoryFact objects, ranked by relevance.
        """
        threshold = min_confidence or self._confidence_threshold
        query_terms = set(query.lower().split())
        scored: list[tuple[float, MemoryFact]] = []

        for fact in self._facts.values():
            # Filter by type
            if fact_type and fact.fact_type != fact_type:
                continue
            # Filter by confidence
            if fact.confidence < threshold:
                continue

            content_terms = set(fact.content.lower().split())
            overlap = len(query_terms & content_terms)
            if overlap > 0:
                score = overlap * fact.confidence * (1.0 + 0.1 * min(fact.access_count, 10))
                scored.append((score, fact))

        scored.sort(key=lambda x: -x[0])
        results = [fact for _, fact in scored[:limit]]

        # Update access stats
        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for fact in results:
            fact.access_count += 1
            fact.last_accessed = now_iso

        return results

    def get_all(
        self,
        fact_type: Optional[FactType] = None,
        min_confidence: Optional[float] = None,
    ) -> list[MemoryFact]:
        """Get all facts, optionally filtered by type and confidence.

        Args:
            fact_type: Optional filter by fact type.
            min_confidence: Optional minimum confidence filter.

        Returns:
            List of MemoryFact objects.
        """
        threshold = min_confidence or 0.0
        results = [
            fact for fact in self._facts.values()
            if (fact_type is None or fact.fact_type == fact_type)
            and fact.confidence >= threshold
        ]
        results.sort(key=lambda f: -f.confidence)
        return results

    def update_confidence(self, fact_id: str, delta: float) -> Optional[MemoryFact]:
        """Adjust a fact's confidence score.

        Args:
            fact_id: The fact to update.
            delta: Amount to adjust (positive = more confident, negative = less).

        Returns:
            The updated MemoryFact, or None if not found.
        """
        fact = self._facts.get(fact_id)
        if fact is None:
            return None
        fact.confidence = max(0.0, min(1.0, fact.confidence + delta))
        if fact.confidence < 0.1:
            # Auto-remove very low confidence facts
            del self._facts[fact_id]
        return fact

    def delete(self, fact_id: str) -> bool:
        """Delete a fact.

        Args:
            fact_id: The fact to delete.

        Returns:
            True if found and deleted, False otherwise.
        """
        return self._facts.pop(fact_id, None) is not None

    def clear(self) -> None:
        """Clear all facts."""
        self._facts.clear()

    @property
    def size(self) -> int:
        """Number of facts currently stored."""
        return len(self._facts)

    def _prune(self) -> None:
        """Remove the lowest-value facts to stay within capacity.

        Scoring: confidence * recency_factor * access_factor.
        The lowest-scoring facts are removed first.
        """
        if len(self._facts) <= self._max_facts:
            return

        now = time.time()
        scored: list[tuple[float, str]] = []

        for fid, fact in self._facts.items():
            # Parse the ISO timestamp to compute recency
            try:
                created = time.mktime(time.strptime(fact.created_at, "%Y-%m-%dT%H:%M:%SZ"))
                age_hours = (now - created) / 3600.0
            except (ValueError, TypeError):
                age_hours = 0.0

            recency = 1.0 / (1.0 + age_hours / 24.0)
            access = 1.0 + min(fact.access_count, 100) * 0.01
            score = fact.confidence * recency * access
            scored.append((score, fid))

        scored.sort(key=lambda x: x[0])
        # Remove the bottom 10% to avoid frequent pruning
        remove_count = max(1, len(self._facts) - self._max_facts + self._max_facts // 10)
        for _, fid in scored[:remove_count]:
            del self._facts[fid]

    def summary(self) -> dict[str, Any]:
        """Return a summary of long-term memory state."""
        type_counts: dict[str, int] = {}
        confidence_sum = 0.0
        for fact in self._facts.values():
            type_counts[fact.fact_type.value] = type_counts.get(fact.fact_type.value, 0) + 1
            confidence_sum += fact.confidence

        avg_confidence = confidence_sum / len(self._facts) if self._facts else 0.0
        return {
            "total_facts": self.size,
            "max_facts": self._max_facts,
            "confidence_threshold": self._confidence_threshold,
            "type_counts": type_counts,
            "average_confidence": round(avg_confidence, 3),
        }
