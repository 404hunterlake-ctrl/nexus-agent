"""IPC Client — Unix socket client for communicating with the Rust core.

This module provides both synchronous and asynchronous clients that connect
to the Rust core process via a Unix domain socket using the NexusMessage
framing protocol.
"""

from __future__ import annotations

import asyncio
import json
import logging
import socket
import struct
import time
import uuid
from typing import Any, Optional

from nexus_ai.config import get_config, IPCConfig
from nexus_ai.ipc.message import MessageFramer

from nexus_ai.protocol import MessageType, NexusMessage

logger = logging.getLogger(__name__)


class IPCClient:
    """Async Unix domain socket client for the Rust core.

    Connects to the Rust core process via a Unix socket, sends NexusMessage
    frames, and receives responses. Supports automatic reconnection and
    request/response correlation via correlation_id.

    Usage:
        client = IPCClient()
        await client.connect()
        response = await client.send_request("nexus-core", MessageType.TASK, {"key": "val"})
        await client.close()
    """

    def __init__(self, config: Optional[IPCConfig] = None) -> None:
        self._config = config or get_config().ipc
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._connected = False
        self._reconnect_count = 0
        self._pending: dict[str, asyncio.Future[NexusMessage]] = {}
        self._recv_task: Optional[asyncio.Task] = None
        self._service_name = get_config().service_name

    @property
    def connected(self) -> bool:
        """Return whether the client is currently connected."""
        return self._connected and self._writer is not None and not self._writer.is_closing()

    async def connect(self) -> None:
        """Connect to the Rust core Unix socket.

        Raises:
            ConnectionError: If the connection cannot be established after
                the configured number of reconnection attempts.
        """
        attempts = 0
        while attempts < self._config.max_reconnect_attempts:
            try:
                self._reader, self._writer = await asyncio.open_unix_connection(
                    self._config.socket_path
                )
                self._connected = True
                self._reconnect_count = attempts
                logger.info(
                    "Connected to Rust core at %s (attempt %d)",
                    self._config.socket_path,
                    attempts + 1,
                )
                # Start the background receive loop
                self._recv_task = asyncio.create_task(self._receive_loop())
                return
            except (ConnectionRefusedError, FileNotFoundError) as exc:
                attempts += 1
                logger.warning(
                    "Connection attempt %d/%d failed: %s",
                    attempts,
                    self._config.max_reconnect_attempts,
                    exc,
                )
                if attempts < self._config.max_reconnect_attempts:
                    await asyncio.sleep(self._config.reconnect_interval_ms / 1000.0)

        raise ConnectionError(
            f"Could not connect to Rust core at {self._config.socket_path} "
            f"after {self._config.max_reconnect_attempts} attempts"
        )

    async def close(self) -> None:
        """Gracefully close the connection."""
        self._connected = False
        if self._recv_task is not None:
            self._recv_task.cancel()
            try:
                await self._recv_task
            except asyncio.CancelledError:
                pass
            self._recv_task = None
        if self._writer is not None:
            self._writer.close()
            await self._writer.wait_closed()
            self._writer = None
            self._reader = None
        # Cancel any pending requests
        for fut in self._pending.values():
            if not fut.done():
                fut.cancel()
        self._pending.clear()
        logger.info("IPC client disconnected")

    async def send_request(
        self,
        target: str,
        msg_type: MessageType,
        payload: dict[str, Any],
        timeout_ms: Optional[int] = None,
    ) -> NexusMessage:
        """Send a request and wait for the correlated response.

        Args:
            target: The target service name (e.g., "nexus-core").
            msg_type: The type of message being sent.
            payload: The message payload dictionary.
            timeout_ms: Optional timeout override in milliseconds.

        Returns:
            The response NexusMessage with matching correlation_id.

        Raises:
            ConnectionError: If not connected and auto-reconnect fails.
            asyncio.TimeoutError: If the response doesn't arrive in time.
        """
        if not self.connected:
            await self._reconnect()

        correlation_id = str(uuid.uuid4())
        message = NexusMessage(
            id=str(uuid.uuid4()),
            source=self._service_name,
            target=target,
            msg_type=msg_type,
            payload=payload,
            timestamp=int(time.time() * 1000),
            correlation_id=correlation_id,
        )

        frame = MessageFramer.frame(message)

        # Register a future for the response
        loop = asyncio.get_running_loop()
        future: asyncio.Future[NexusMessage] = loop.create_future()
        self._pending[correlation_id] = future

        # Send the frame
        assert self._writer is not None
        self._writer.write(frame)
        await self._writer.drain()

        # Wait for response
        timeout = (timeout_ms or self._config.request_timeout_ms) / 1000.0
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(correlation_id, None)
            raise
        except Exception:
            self._pending.pop(correlation_id, None)
            raise

    async def send_notification(
        self,
        target: str,
        msg_type: MessageType,
        payload: dict[str, Any],
    ) -> None:
        """Send a fire-and-forget notification (no response expected).

        Args:
            target: The target service name.
            msg_type: The type of message being sent.
            payload: The message payload dictionary.
        """
        if not self.connected:
            await self._reconnect()

        message = NexusMessage(
            id=str(uuid.uuid4()),
            source=self._service_name,
            target=target,
            msg_type=msg_type,
            payload=payload,
            timestamp=int(time.time() * 1000),
            correlation_id=str(uuid.uuid4()),
        )

        frame = MessageFramer.frame(message)
        assert self._writer is not None
        self._writer.write(frame)
        await self._writer.drain()

    async def _receive_loop(self) -> None:
        """Background task that reads frames and resolves pending futures."""
        try:
            while self._connected and self._reader is not None:
                message = await MessageFramer.read_frame_async(self._reader)
                correlation_id = message.correlation_id

                # Check if this is a response to a pending request
                future = self._pending.pop(correlation_id, None)
                if future is not None and not future.done():
                    future.set_result(message)
                else:
                    # Unsolicited message — log it
                    logger.debug(
                        "Received unsolicited message: type=%s from=%s",
                        message.msg_type.value,
                        message.source,
                    )
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("Receive loop error: %s", exc)
            self._connected = False
            # Fail all pending requests
            for fut in self._pending.values():
                if not fut.done():
                    fut.set_exception(ConnectionError(f"Connection lost: {exc}"))
            self._pending.clear()

    async def _reconnect(self) -> None:
        """Attempt to reconnect to the Rust core."""
        logger.info("Attempting to reconnect to Rust core...")
        await self.close()
        await self.connect()


class SyncIPCClient:
    """Synchronous wrapper around IPCClient for non-async contexts.

    Creates its own event loop and runs async operations synchronously.
    Not suitable for use inside an existing async event loop.
    """

    def __init__(self, config: Optional[IPCConfig] = None) -> None:
        self._async_client = IPCClient(config)
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _get_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create the event loop."""
        if self._loop is None or self._loop.is_closed():
            self._loop = asyncio.new_event_loop()
        return self._loop

    def connect(self) -> None:
        """Connect to the Rust core synchronously."""
        self._get_loop().run_until_complete(self._async_client.connect())

    def close(self) -> None:
        """Close the connection synchronously."""
        self._get_loop().run_until_complete(self._async_client.close())
        if self._loop and not self._loop.is_closed():
            self._loop.close()
            self._loop = None

    def send_request(
        self,
        target: str,
        msg_type: MessageType,
        payload: dict[str, Any],
        timeout_ms: Optional[int] = None,
    ) -> NexusMessage:
        """Send a request and wait for the response synchronously."""
        return self._get_loop().run_until_complete(
            self._async_client.send_request(target, msg_type, payload, timeout_ms)
        )

    def send_notification(
        self,
        target: str,
        msg_type: MessageType,
        payload: dict[str, Any],
    ) -> None:
        """Send a notification synchronously."""
        self._get_loop().run_until_complete(
            self._async_client.send_notification(target, msg_type, payload)
        )
