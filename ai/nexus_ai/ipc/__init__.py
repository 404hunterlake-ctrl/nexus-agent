"""IPC module — Unix socket communication with the Rust core."""

from nexus_ai.ipc.client import IPCClient
from nexus_ai.ipc.message import MessageFramer

__all__ = ["IPCClient", "MessageFramer"]
