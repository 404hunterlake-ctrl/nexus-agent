"""Document Indexer — Index and store document chunks for retrieval.

Provides a simple TF-IDF based indexer for document chunks. Supports
adding, removing, and searching for documents. In production, this
would be backed by a vector database (Pinecone, Weaviate, etc.) or
a local vector store (ChromaDB, FAISS).
"""

from __future__ import annotations

import logging
import math
import re
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Optional

from nexus_ai.rag.chunker import Chunk, TextChunker

logger = logging.getLogger(__name__)


@dataclass
class Document:
    """Represents a document to be indexed.

    Attributes:
        id: Unique document identifier.
        title: Document title.
        content: Full document text.
        source: Source URL or file path.
        metadata: Additional metadata.
        created_at: ISO 8601 timestamp.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    content: str = ""
    source: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""


@dataclass
class IndexedChunk:
    """A chunk that has been indexed with term frequencies.

    Attributes:
        chunk: The original Chunk.
        term_freqs: Term frequency map for this chunk.
        norm: L2 norm of the TF-IDF vector (computed at query time).
    """

    chunk: Chunk
    term_freqs: dict[str, int] = field(default_factory=dict)
    norm: float = 0.0


class DocumentIndexer:
    """TF-IDF based document indexer for RAG retrieval.

    Indexes document chunks using term frequency-inverse document
    frequency (TF-IDF) scoring. Provides relevance-ranked search
    results for natural language queries.

    The indexer maintains:
        - A collection of indexed chunks with their term frequencies
        - A document frequency map (how many chunks contain each term)
        - A total chunk count for IDF computation

    Usage:
        indexer = DocumentIndexer()
        doc = Document(title="Python Guide", content="Python is great...")
        indexer.index_document(doc)
        results = indexer.search("python tutorial", max_results=5)
    """

    def __init__(self) -> None:
        self._chunks: dict[str, IndexedChunk] = {}
        self._doc_freqs: dict[str, int] = defaultdict(int)
        self._total_chunks = 0
        self._chunker = TextChunker()

    def index_document(self, document: Document) -> list[Chunk]:
        """Index a document by chunking and computing term frequencies.

        Args:
            document: The document to index.

        Returns:
            List of Chunk objects created from the document.
        """
        chunks = self._chunker.chunk(
            document_id=document.id,
            text=document.content,
            metadata={"title": document.title, "source": document.source, **document.metadata},
        )

        for chunk in chunks:
            self._index_chunk(chunk)

        logger.info(
            "Indexed document '%s': %d chunks created (total: %d)",
            document.title,
            len(chunks),
            self._total_chunks,
        )
        return chunks

    def index_text(self, document_id: str, text: str, title: str = "", source: str = "") -> list[Chunk]:
        """Convenience method to index raw text.

        Args:
            document_id: The document ID.
            text: The text to index.
            title: Optional document title.
            source: Optional source path/URL.

        Returns:
            List of Chunk objects created.
        """
        doc = Document(id=document_id, title=title, content=text, source=source)
        return self.index_document(doc)

    def _index_chunk(self, chunk: Chunk) -> None:
        """Index a single chunk with term frequency computation.

        Args:
            chunk: The chunk to index.
        """
        tokens = self._tokenize(chunk.content)
        term_freqs = Counter(tokens)

        indexed = IndexedChunk(chunk=chunk, term_freqs=dict(term_freqs))
        self._chunks[chunk.id] = indexed
        self._total_chunks += 1

        # Update document frequencies
        for term in term_freqs:
            self._doc_freqs[term] += 1

    def remove_document(self, document_id: str) -> int:
        """Remove all chunks for a document.

        Args:
            document_id: The document to remove.

        Returns:
            Number of chunks removed.
        """
        chunk_ids = [
            cid for cid, ic in self._chunks.items()
            if ic.chunk.document_id == document_id
        ]

        for cid in chunk_ids:
            indexed = self._chunks.pop(cid)
            # Update document frequencies
            for term in indexed.term_freqs:
                self._doc_freqs[term] = max(0, self._doc_freqs[term] - 1)
                if self._doc_freqs[term] == 0:
                    del self._doc_freqs[term]
            self._total_chunks -= 1

        logger.info("Removed document %s: %d chunks", document_id, len(chunk_ids))
        return len(chunk_ids)

    def search(
        self,
        query: str,
        max_results: int = 5,
        min_score: float = 0.1,
        document_id: Optional[str] = None,
    ) -> list[tuple[Chunk, float]]:
        """Search for chunks relevant to a query using TF-IDF cosine similarity.

        Args:
            query: The search query.
            max_results: Maximum number of results.
            min_score: Minimum relevance score (0.0-1.0).
            document_id: Optional filter to search within a specific document.

        Returns:
            List of (Chunk, score) tuples, sorted by relevance (highest first).
        """
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        query_tf = Counter(query_tokens)

        # Compute query vector
        query_vec: dict[str, float] = {}
        for term, count in query_tf.items():
            tf = 1.0 + math.log(count) if count > 0 else 0.0
            idf = math.log(self._total_chunks / (1 + self._doc_freqs.get(term, 0)))
            query_vec[term] = tf * idf

        query_norm = math.sqrt(sum(v ** 2 for v in query_vec.values()))
        if query_norm == 0:
            return []

        # Score each chunk
        scored: list[tuple[str, float]] = []
        for cid, indexed in self._chunks.items():
            if document_id and indexed.chunk.document_id != document_id:
                continue

            dot_product = 0.0
            chunk_norm = 0.0

            for term, count in indexed.term_freqs.items():
                tf = 1.0 + math.log(count) if count > 0 else 0.0
                idf = math.log(self._total_chunks / (1 + self._doc_freqs.get(term, 0)))
                tfidf = tf * idf
                chunk_norm += tfidf ** 2

                if term in query_vec:
                    dot_product += tfidf * query_vec[term]

            chunk_norm = math.sqrt(chunk_norm)
            if chunk_norm == 0:
                continue

            score = dot_product / (query_norm * chunk_norm)
            if score >= min_score:
                scored.append((cid, score))

        scored.sort(key=lambda x: -x[1])
        results = [(self._chunks[cid].chunk, score) for cid, score in scored[:max_results]]

        return results

    @property
    def total_chunks(self) -> int:
        """Total number of indexed chunks."""
        return self._total_chunks

    @property
    def vocabulary_size(self) -> int:
        """Number of unique terms in the index."""
        return len(self._doc_freqs)

    def summary(self) -> dict[str, Any]:
        """Return a summary of the index state."""
        return {
            "total_chunks": self._total_chunks,
            "vocabulary_size": self.vocabulary_size,
            "unique_documents": len({ic.chunk.document_id for ic in self._chunks.values()}),
        }

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """Tokenize text into lowercase terms.

        Simple tokenizer that splits on non-alphanumeric characters,
        removes very short tokens, and lowercases.

        Args:
            text: The text to tokenize.

        Returns:
            List of token strings.
        """
        tokens = re.findall(r'[a-zA-Z0-9]{2,}', text.lower())
        # Remove common stop words
        stop_words = {
            "the", "and", "for", "are", "but", "not", "you", "all",
            "can", "had", "her", "was", "one", "our", "out", "has",
            "have", "been", "from", "this", "that", "with", "they",
            "will", "what", "when", "make", "like", "just", "over",
            "such", "take", "than", "them", "very", "also", "into",
        }
        return [t for t in tokens if t not in stop_words]
