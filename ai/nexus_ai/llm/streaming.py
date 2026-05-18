"""Streaming Response Handler — Processes LLM streaming responses.

Provides structured handling of streaming LLM responses, including
chunk assembly, tool call accumulation, and callback-based processing.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Callable, Optional

logger = logging.getLogger(__name__)


class StreamEventType(str, Enum):
    """Types of events in a streaming response."""

    CONTENT = "content"
    TOOL_CALL_START = "tool_call_start"
    TOOL_CALL_DELTA = "tool_call_delta"
    TOOL_CALL_END = "tool_call_end"
    DONE = "done"
    ERROR = "error"


@dataclass
class StreamChunk:
    """A single chunk from a streaming response.

    Attributes:
        event_type: The type of stream event.
        content: Text content for CONTENT events.
        tool_call_id: Tool call ID for TOOL_CALL events.
        tool_call_name: Function name for TOOL_CALL events.
        tool_call_args: Partial or complete arguments for TOOL_CALL events.
        finish_reason: Reason for DONE events.
        timestamp: Unix timestamp of the chunk.
    """

    event_type: StreamEventType = StreamEventType.CONTENT
    content: str = ""
    tool_call_id: str = ""
    tool_call_name: str = ""
    tool_call_args: str = ""
    finish_reason: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class ToolCallAccumulator:
    """Accumulates streaming tool call fragments into complete calls.

    The OpenAI streaming API sends tool calls in fragments:
    first a tool_call_start with the ID and name, then a series
    of tool_call_delta events with argument fragments, and finally
    a tool_call_end.
    """

    id: str = ""
    name: str = ""
    args_fragments: list[str] = field(default_factory=list)
    is_complete: bool = False

    def add_fragment(self, args_delta: str) -> None:
        """Add an argument fragment to the accumulator.

        Args:
            args_delta: The partial arguments string.
        """
        self.args_fragments.append(args_delta)

    def complete(self) -> tuple[str, dict[str, Any]]:
        """Mark the tool call as complete and parse the arguments.

        Returns:
            A tuple of (function_name, parsed_arguments_dict).

        Raises:
            ValueError: If the accumulated arguments are not valid JSON.
        """
        self.is_complete = True
        raw_args = "".join(self.args_fragments)
        try:
            parsed = json.loads(raw_args) if raw_args.strip() else {}
        except json.JSONDecodeError as exc:
            logger.warning("Failed to parse tool call arguments: %s", exc)
            parsed = {"_raw_args": raw_args}
        return self.name, parsed


@dataclass
class StreamResult:
    """Assembled result from a complete streaming response.

    Attributes:
        content: The full assembled text content.
        tool_calls: List of completed tool calls as (name, args) tuples.
        finish_reason: Why the model stopped generating.
        total_chunks: Number of chunks received.
        elapsed_seconds: Total time from first to last chunk.
    """

    content: str = ""
    tool_calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    finish_reason: str = ""
    total_chunks: int = 0
    elapsed_seconds: float = 0.0


class StreamHandler:
    """Handles streaming LLM responses with chunk processing and assembly.

    Provides callback-based processing for real-time handling of stream
    events, as well as a convenient method to collect the full response.

    Usage:
        handler = StreamHandler(on_content=print)
        result = await handler.collect(stream)
        print(result.content)
    """

    def __init__(
        self,
        on_content: Optional[Callable[[str], None]] = None,
        on_tool_call: Optional[Callable[[str, dict[str, Any]], None]] = None,
        on_done: Optional[Callable[[StreamResult], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """Initialize the stream handler.

        Args:
            on_content: Callback for each content chunk.
            on_tool_call: Callback when a tool call is complete.
            on_done: Callback when the stream is done.
            on_error: Callback on stream error.
        """
        self._on_content = on_content
        self._on_tool_call = on_tool_call
        self._on_done = on_done
        self._on_error = on_error

    async def collect(self, stream: AsyncIterator[Any]) -> StreamResult:
        """Collect a complete streaming response.

        Processes all chunks from the stream, invokes callbacks, and
        returns the assembled result.

        Args:
            stream: An async iterator of OpenAI streaming chunks.

        Returns:
            The complete StreamResult with assembled content and tool calls.
        """
        content_parts: list[str] = []
        tool_calls: dict[str, ToolCallAccumulator] = {}
        completed_tool_calls: list[tuple[str, dict[str, Any]]] = []
        total_chunks = 0
        finish_reason = ""
        start_time = time.time()

        try:
            async for chunk in stream:
                total_chunks += 1

                if not chunk.choices:
                    continue

                choice = chunk.choices[0]
                delta = choice.delta

                # Content delta
                if delta.content:
                    content_parts.append(delta.content)
                    if self._on_content:
                        self._on_content(delta.content)

                # Tool call deltas
                if delta.tool_calls:
                    for tc_delta in delta.tool_calls:
                        tc_index = tc_delta.index
                        tc_id = str(tc_index)

                        # Start of a tool call
                        if tc_delta.id:
                            if tc_id not in tool_calls:
                                tool_calls[tc_id] = ToolCallAccumulator()
                            tool_calls[tc_id].id = tc_delta.id
                            if tc_delta.function and tc_delta.function.name:
                                tool_calls[tc_id].name = tc_delta.function.name

                        # Arguments fragment
                        if tc_delta.function and tc_delta.function.arguments:
                            if tc_id not in tool_calls:
                                tool_calls[tc_id] = ToolCallAccumulator()
                            tool_calls[tc_id].add_fragment(tc_delta.function.arguments)

                # Finish reason
                if choice.finish_reason:
                    finish_reason = choice.finish_reason

                    # Complete all tool calls
                    for tc_id, accumulator in tool_calls.items():
                        if not accumulator.is_complete and accumulator.name:
                            name, args = accumulator.complete()
                            completed_tool_calls.append((name, args))
                            if self._on_tool_call:
                                self._on_tool_call(name, args)

        except Exception as exc:
            error_msg = f"Stream error: {exc}"
            logger.error(error_msg)
            if self._on_error:
                self._on_error(error_msg)

        elapsed = time.time() - start_time
        full_content = "".join(content_parts)

        result = StreamResult(
            content=full_content,
            tool_calls=completed_tool_calls,
            finish_reason=finish_reason,
            total_chunks=total_chunks,
            elapsed_seconds=elapsed,
        )

        if self._on_done:
            self._on_done(result)

        return result

    @staticmethod
    async def to_async_iterator(
        stream_coroutine: Any,
    ) -> AsyncIterator[str]:
        """Convert a streaming completion to a simple string iterator.

        This is a convenience wrapper that yields only the content
        portions of a streaming response.

        Args:
            stream_coroutine: The async stream from LLMClient.stream().

        Yields:
            String content chunks.
        """
        async for chunk in stream_coroutine:
            yield chunk
