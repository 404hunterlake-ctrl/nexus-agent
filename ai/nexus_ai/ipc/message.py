"""IPC Message Framing — 4-byte length prefix + JSON encoding.

All messages between the Python AI layer and the Rust core use a simple
framing protocol: a 4-byte big-endian length prefix followed by a UTF-8
encoded JSON payload. This allows both sides to read complete messages
from a stream socket without ambiguity.
"""

from __future__ import annotations

import json
import struct
from typing import Any

from pydantic import BaseModel

from nexus_ai.protocol import NexusMessage


class MessageFramer:
    """Handles framing and unframing of NexusMessage over a byte stream.

    Frame format:
        [4 bytes: big-endian uint32 payload length][N bytes: UTF-8 JSON]
    """

    LENGTH_PREFIX_BYTES = 4
    MAX_FRAME_SIZE = 10 * 1024 * 1024  # 10 MiB safety cap

    @staticmethod
    def frame(message: NexusMessage) -> bytes:
        """Encode a NexusMessage into a framed byte sequence.

        Args:
            message: The NexusMessage to encode.

        Returns:
            A bytes object with a 4-byte length prefix followed by JSON.

        Raises:
            ValueError: If the encoded payload exceeds the maximum frame size.
        """
        payload = message.model_dump(by_alias=True)
        json_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if len(json_bytes) > MessageFramer.MAX_FRAME_SIZE:
            raise ValueError(
                f"Frame payload size {len(json_bytes)} exceeds maximum "
                f"{MessageFramer.MAX_FRAME_SIZE} bytes"
            )
        length_prefix = struct.pack(">I", len(json_bytes))
        return length_prefix + json_bytes

    @staticmethod
    def unframe(data: bytes) -> NexusMessage:
        """Decode a framed byte sequence into a NexusMessage.

        Args:
            data: The raw bytes (including the 4-byte length prefix).

        Returns:
            The decoded NexusMessage.

        Raises:
            ValueError: If the data is too short or the length prefix doesn't match.
        """
        if len(data) < MessageFramer.LENGTH_PREFIX_BYTES:
            raise ValueError(
                f"Data too short to contain length prefix: {len(data)} bytes"
            )
        declared_length = struct.unpack(">I", data[:4])[0]
        json_bytes = data[4:]
        if len(json_bytes) != declared_length:
            raise ValueError(
                f"Declared length {declared_length} does not match actual "
                f"payload length {len(json_bytes)}"
            )
        payload = json.loads(json_bytes.decode("utf-8"))
        return NexusMessage.model_validate(payload)

    @staticmethod
    def read_frame_from_reader(reader) -> bytes:
        """Read exactly one frame from a stream reader.

        This is a helper for async stream reading. The reader must support
        readexactly(n) -> bytes (like asyncio.StreamReader).

        Args:
            reader: An object with an async readexactly(n) method.

        Returns:
            The complete frame bytes (including length prefix).
        """
        import asyncio

        async def _read() -> bytes:
            length_prefix = await reader.readexactly(MessageFramer.LENGTH_PREFIX_BYTES)
            declared_length = struct.unpack(">I", length_prefix)[0]
            if declared_length > MessageFramer.MAX_FRAME_SIZE:
                raise ValueError(
                    f"Declared frame size {declared_length} exceeds maximum"
                )
            payload = await reader.readexactly(declared_length)
            return length_prefix + payload

        # If we're inside an event loop, this works; otherwise caller should
        # use the async version directly.
        try:
            loop = asyncio.get_running_loop()
            return loop.run_until_complete(_read())
        except RuntimeError:
            # No running loop — return the coroutine for the caller to await
            return _read()  # type: ignore[return-value]

    @staticmethod
    async def read_frame_async(reader) -> NexusMessage:
        """Asynchronously read one framed NexusMessage from a stream.

        Args:
            reader: An asyncio.StreamReader or compatible object.

        Returns:
            The decoded NexusMessage.
        """
        length_prefix = await reader.readexactly(MessageFramer.LENGTH_PREFIX_BYTES)
        declared_length = struct.unpack(">I", length_prefix)[0]
        if declared_length > MessageFramer.MAX_FRAME_SIZE:
            raise ValueError(f"Declared frame size {declared_length} exceeds maximum")
        payload = await reader.readexactly(declared_length)
        json_data = json.loads(payload.decode("utf-8"))
        return NexusMessage.model_validate(json_data)
