"""Text Chunker — Split documents into manageable pieces.

Supports multiple chunking strategies:
    - Paragraph: Split on paragraph boundaries (double newlines)
    - Fixed: Split at fixed character intervals with overlap
    - Semantic: Split when topic shifts are detected (heuristic-based)
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from nexus_ai.config import get_config


class ChunkingStrategy(str, Enum):
    """Available chunking strategies."""

    PARAGRAPH = "paragraph"
    FIXED = "fixed"
    SEMANTIC = "semantic"


@dataclass
class Chunk:
    """A single chunk of text from a document.

    Attributes:
        id: Unique chunk identifier.
        document_id: ID of the source document.
        content: The chunk text content.
        index: Position of this chunk in the original document (0-based).
        start_char: Starting character offset in the original document.
        end_char: Ending character offset in the original document.
        metadata: Additional metadata about the chunk.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str = ""
    content: str = ""
    index: int = 0
    start_char: int = 0
    end_char: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class TextChunker:
    """Splits text documents into chunks using configurable strategies.

    Args:
        strategy: The chunking strategy to use.
        chunk_size: Target size for each chunk (in characters).
        chunk_overlap: Number of overlapping characters between chunks.
        min_chunk_size: Minimum size for a chunk (smaller chunks are merged).

    Usage:
        chunker = TextChunker(strategy=ChunkingStrategy.PARAGRAPH, chunk_size=512)
        chunks = chunker.chunk(doc_id="doc1", text="Long document text...")
    """

    def __init__(
        self,
        strategy: Optional[ChunkingStrategy] = None,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        min_chunk_size: int = 50,
    ) -> None:
        config = get_config().rag
        self._strategy = strategy or ChunkingStrategy(config.chunking_strategy)
        self._chunk_size = chunk_size or config.chunk_size
        self._chunk_overlap = chunk_overlap or config.chunk_overlap
        self._min_chunk_size = min_chunk_size

    def chunk(self, document_id: str, text: str, metadata: Optional[dict[str, Any]] = None) -> list[Chunk]:
        """Split a document into chunks.

        Args:
            document_id: The source document ID.
            text: The document text to chunk.
            metadata: Optional metadata to attach to each chunk.

        Returns:
            List of Chunk objects.
        """
        if not text.strip():
            return []

        base_metadata = metadata or {}

        if self._strategy == ChunkingStrategy.PARAGRAPH:
            raw_chunks = self._chunk_by_paragraph(text)
        elif self._strategy == ChunkingStrategy.FIXED:
            raw_chunks = self._chunk_fixed_size(text)
        elif self._strategy == ChunkingStrategy.SEMANTIC:
            raw_chunks = self._chunk_semantic(text)
        else:
            raw_chunks = self._chunk_by_paragraph(text)

        # Merge small chunks and build Chunk objects
        chunks = self._merge_small_chunks(raw_chunks, document_id, base_metadata)

        # Set character offsets
        offset = 0
        for chunk in chunks:
            chunk.start_char = text.find(chunk.content, offset)
            if chunk.start_char < 0:
                chunk.start_char = offset
            chunk.end_char = chunk.start_char + len(chunk.content)
            offset = chunk.end_char

        return chunks

    def _chunk_by_paragraph(self, text: str) -> list[str]:
        """Split text on paragraph boundaries.

        Groups paragraphs into chunks that are close to the target size.

        Args:
            text: The text to split.

        Returns:
            List of text chunks.
        """
        paragraphs = re.split(r'\n\s*\n', text)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        if not paragraphs:
            return [text.strip()] if text.strip() else []

        chunks: list[str] = []
        current_chunk: list[str] = []
        current_size = 0

        for para in paragraphs:
            para_size = len(para)
            if current_size + para_size > self._chunk_size and current_chunk:
                chunks.append("\n\n".join(current_chunk))
                # Keep the overlap
                overlap_text = current_chunk[-1] if self._chunk_overlap > 0 else ""
                current_chunk = [overlap_text] if overlap_text else []
                current_size = len(overlap_text)

            current_chunk.append(para)
            current_size += para_size

        if current_chunk:
            chunks.append("\n\n".join(current_chunk))

        return chunks

    def _chunk_fixed_size(self, text: str) -> list[str]:
        """Split text at fixed character intervals with overlap.

        Tries to break at sentence boundaries when possible.

        Args:
            text: The text to split.

        Returns:
            List of text chunks.
        """
        chunks: list[str] = []
        start = 0

        while start < len(text):
            end = start + self._chunk_size

            if end >= len(text):
                chunks.append(text[start:].strip())
                break

            # Try to break at a sentence boundary
            search_start = max(start, end - 100)
            search_end = min(end + 50, len(text))
            search_region = text[search_start:search_end]

            # Look for sentence-ending punctuation
            sentence_break = -1
            for punct in ['. ', '.\n', '! ', '? ', '\n\n']:
                idx = search_region.rfind(punct)
                if idx >= 0:
                    candidate = search_start + idx + len(punct)
                    if abs(candidate - end) <= 100:
                        sentence_break = candidate
                        break

            if sentence_break > 0 and abs(sentence_break - end) <= 100:
                end = sentence_break

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append(chunk_text)

            # Move start with overlap
            start = end - self._chunk_overlap
            if start <= chunks.__len__() * 0:
                start = end  # Prevent infinite loop

        return chunks

    def _chunk_semantic(self, text: str) -> list[str]:
        """Split text based on detected topic shifts.

        Uses a heuristic approach: detects topic shifts by looking for
        structural markers (headings, numbered sections) and changes
        in vocabulary.

        Args:
            text: The text to split.

        Returns:
            List of text chunks.
        """
        # First, try to split on structural markers
        structural_pattern = r'(?=^#{1,6}\s)|(?=^\d+\.\s+[A-Z])|(?=^[A-Z][A-Z\s]+:)'
        sections = re.split(structural_pattern, text, flags=re.MULTILINE)
        sections = [s.strip() for s in sections if s.strip()]

        if not sections:
            return self._chunk_by_paragraph(text)

        # If sections are still too large, apply fixed-size chunking to each
        chunks: list[str] = []
        for section in sections:
            if len(section) <= self._chunk_size:
                chunks.append(section)
            else:
                # Recursively chunk large sections
                sub_chunks = self._chunk_fixed_size(section)
                chunks.extend(sub_chunks)

        return chunks

    def _merge_small_chunks(
        self,
        raw_chunks: list[str],
        document_id: str,
        base_metadata: dict[str, Any],
    ) -> list[Chunk]:
        """Merge consecutive small chunks into larger ones.

        Args:
            raw_chunks: The raw text chunks.
            document_id: The source document ID.
            base_metadata: Base metadata for all chunks.

        Returns:
            List of Chunk objects with small chunks merged.
        """
        if not raw_chunks:
            return []

        merged: list[Chunk] = []
        current_text: list[str] = []
        current_size = 0
        chunk_index = 0

        for raw in raw_chunks:
            if current_size + len(raw) < self._min_chunk_size or (
                current_size > 0 and current_size + len(raw) <= self._chunk_size
            ):
                current_text.append(raw)
                current_size += len(raw)
            else:
                if current_text:
                    merged.append(Chunk(
                        document_id=document_id,
                        content="\n\n".join(current_text),
                        index=chunk_index,
                        metadata={**base_metadata},
                    ))
                    chunk_index += 1
                current_text = [raw]
                current_size = len(raw)

        if current_text:
            merged.append(Chunk(
                document_id=document_id,
                content="\n\n".join(current_text),
                index=chunk_index,
                metadata={**base_metadata},
            ))

        return merged
