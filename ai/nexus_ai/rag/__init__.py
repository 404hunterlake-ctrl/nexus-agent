"""RAG module — Document indexing, retrieval, and chunking."""

from nexus_ai.rag.chunker import TextChunker, ChunkingStrategy, Chunk
from nexus_ai.rag.indexer import DocumentIndexer, Document
from nexus_ai.rag.retriever import ContextRetriever, RetrievalResult

__all__ = [
    "TextChunker",
    "ChunkingStrategy",
    "Chunk",
    "DocumentIndexer",
    "Document",
    "ContextRetriever",
    "RetrievalResult",
]
