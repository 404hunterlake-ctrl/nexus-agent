"""Context Retriever — Retrieve relevant context for agent queries.

The retriever combines the document indexer and chunker to provide
a high-level interface for retrieving relevant context from the
knowledge base. It also integrates with the LLM for query
reformulation and result ranking.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from nexus_ai.llm.client import LLMClient
from nexus_ai.rag.indexer import DocumentIndexer, Document
from nexus_ai.rag.chunker import Chunk

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    """Result from a context retrieval operation.

    Attributes:
        query: The original query.
        reformulated_query: The query after reformulation (if applied).
        chunks: The retrieved chunks with their relevance scores.
        total_candidates: Total number of candidate chunks before filtering.
        elapsed_ms: Retrieval time in milliseconds.
    """

    query: str = ""
    reformulated_query: str = ""
    chunks: list[tuple[Chunk, float]] = field(default_factory=list)
    total_candidates: int = 0
    elapsed_ms: float = 0.0

    @property
    def context_text(self) -> str:
        """Assemble the retrieved chunks into a single context string.

        Returns:
            Concatenated chunk contents with source metadata.
        """
        parts: list[str] = []
        for chunk, score in self.chunks:
            source = chunk.metadata.get("source", chunk.document_id)
            parts.append(f"[Source: {source}, Score: {score:.2f}]\n{chunk.content}")
        return "\n\n---\n\n".join(parts)

    @property
    def top_chunk(self) -> Optional[Chunk]:
        """Return the top-scoring chunk, or None if no results."""
        if self.chunks:
            return self.chunks[0][0]
        return None


class ContextRetriever:
    """High-level context retrieval for agent queries.

    Combines the document indexer with optional LLM-based query
    reformulation to provide the most relevant context for agent
    reasoning.

    Args:
        indexer: The document indexer to search against.
        llm_client: Optional LLM client for query reformulation.
        max_results: Maximum number of chunks to retrieve.
        min_score: Minimum relevance score threshold.
        enable_reformulation: Whether to reformulate queries with LLM.

    Usage:
        retriever = ContextRetriever(indexer=indexer)
        result = retriever.retrieve("How do I deploy to AWS?")
        print(result.context_text)
    """

    def __init__(
        self,
        indexer: DocumentIndexer,
        llm_client: Optional[LLMClient] = None,
        max_results: int = 5,
        min_score: float = 0.1,
        enable_reformulation: bool = False,
    ) -> None:
        self._indexer = indexer
        self._llm_client = llm_client
        self._max_results = max_results
        self._min_score = min_score
        self._enable_reformulation = enable_reformulation

    async def retrieve(
        self,
        query: str,
        max_results: Optional[int] = None,
        document_id: Optional[str] = None,
    ) -> RetrievalResult:
        """Retrieve relevant context for a query.

        Optionally reformulates the query using the LLM for better
        retrieval, then searches the index and returns scored results.

        Args:
            query: The search query.
            max_results: Override the default maximum results.
            document_id: Optional document filter.

        Returns:
            A RetrievalResult with the retrieved chunks.
        """
        import time
        start = time.monotonic()

        reformulated = query

        # Optional query reformulation
        if self._enable_reformulation and self._llm_client:
            reformulated = await self._reformulate_query(query)

        # Search the index
        max_res = max_results or self._max_results
        chunks = self._indexer.search(
            query=reformulated,
            max_results=max_res,
            min_score=self._min_score,
            document_id=document_id,
        )

        elapsed_ms = (time.monotonic() - start) * 1000

        return RetrievalResult(
            query=query,
            reformulated_query=reformulated,
            chunks=chunks,
            total_candidates=self._indexer.total_chunks,
            elapsed_ms=elapsed_ms,
        )

    async def retrieve_and_format(
        self,
        query: str,
        max_results: Optional[int] = None,
        document_id: Optional[str] = None,
    ) -> str:
        """Retrieve context and return it as a formatted string.

        Convenience method that calls retrieve() and returns the
        assembled context text.

        Args:
            query: The search query.
            max_results: Override maximum results.
            document_id: Optional document filter.

        Returns:
            Formatted context string.
        """
        result = await self.retrieve(query, max_results, document_id)
        return result.context_text

    async def _reformulate_query(self, query: str) -> str:
        """Use the LLM to reformulate a query for better retrieval.

        Generates a more specific, keyword-rich version of the query
        that is likely to produce better search results.

        Args:
            query: The original query.

        Returns:
            The reformulated query string.
        """
        if self._llm_client is None:
            return query

        try:
            system = (
                "You are a query reformulation assistant. Given a user query, "
                "produce a concise, keyword-rich version optimized for document "
                "retrieval. Output ONLY the reformulated query, nothing else."
            )
            messages = [
                {"role": "system", "content": system},
                {"role": "user", "content": query},
            ]
            response = await self._llm_client.complete(
                messages, max_tokens=100, temperature=0.3
            )
            reformulated = response.content.strip()
            if reformulated:
                logger.debug("Query reformulated: '%s' -> '%s'", query, reformulated)
                return reformulated
        except Exception as exc:
            logger.warning("Query reformulation failed: %s", exc)

        return query

    def add_document(self, document: Document) -> list[Chunk]:
        """Add a document to the knowledge base.

        Convenience method that indexes a document through the
        underlying indexer.

        Args:
            document: The document to add.

        Returns:
            List of created chunks.
        """
        return self._indexer.index_document(document)

    def summary(self) -> dict[str, Any]:
        """Return a summary of the retriever and its index."""
        return {
            "index": self._indexer.summary(),
            "max_results": self._max_results,
            "min_score": self._min_score,
            "reformulation_enabled": self._enable_reformulation,
        }
