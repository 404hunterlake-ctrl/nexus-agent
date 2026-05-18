"""MCP Protocol Client — Connect to MCP servers and invoke tools.

The MCP (Model Context Protocol) client connects to MCP servers,
discovers their available tools and resources, and executes tool calls
through the MCP protocol. This allows NEXUS to extend its capabilities
by connecting to external tool servers.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


@dataclass
class MCPServerConfig:
    """Configuration for an MCP server connection.

    Attributes:
        server_id: Unique identifier for this server.
        name: Human-readable server name.
        url: The server URL (for HTTP/SSE transport).
        command: The command to start the server (for stdio transport).
        args: Arguments for the stdio command.
        env: Environment variables for the server process.
        transport: Transport type ("http", "sse", or "stdio").
        enabled: Whether the server is enabled.
    """

    server_id: str
    name: str
    url: str = ""
    command: str = ""
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    transport: str = "http"
    enabled: bool = True


@dataclass
class MCPToolInfo:
    """Information about a tool exposed by an MCP server.

    Attributes:
        name: The tool name.
        description: What the tool does.
        parameters: JSON Schema of the tool's parameters.
        server_id: The server that provides this tool.
    """

    name: str
    description: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    server_id: str = ""


@dataclass
class MCPConnection:
    """Represents an active connection to an MCP server.

    Attributes:
        server_id: The connected server's ID.
        config: The server configuration.
        tools: Tools provided by this server.
        is_connected: Whether the connection is active.
        client: The httpx client for HTTP transport.
    """

    server_id: str
    config: MCPServerConfig
    tools: list[MCPToolInfo] = field(default_factory=list)
    is_connected: bool = False
    client: Optional[httpx.AsyncClient] = None


class MCPClient:
    """Client for connecting to and interacting with MCP servers.

    Manages connections to multiple MCP servers, discovers their tools,
    and executes tool calls through the MCP protocol.

    Usage:
        client = MCPClient()
        await client.connect_server(MCPServerConfig(
            server_id="my-server",
            name="My MCP Server",
            url="http://localhost:3000",
        ))
        tools = client.list_tools()
        result = await client.call_tool("my-server", "some_tool", {"arg": "value"})
    """

    def __init__(self) -> None:
        self._connections: dict[str, MCPConnection] = {}

    async def connect_server(self, config: MCPServerConfig) -> bool:
        """Connect to an MCP server and discover its tools.

        Args:
            config: The server configuration.

        Returns:
            True if the connection was successful.
        """
        if not config.enabled:
            logger.info("Server %s is disabled, skipping", config.server_id)
            return False

        connection = MCPConnection(
            server_id=config.server_id,
            config=config,
        )

        try:
            if config.transport in ("http", "sse"):
                connection.client = httpx.AsyncClient(
                    base_url=config.url,
                    timeout=30.0,
                )
                # Discover tools via the MCP protocol
                tools = await self._discover_tools_http(connection)
                connection.tools = tools
                connection.is_connected = True

            elif config.transport == "stdio":
                # For stdio transport, we would launch the process
                # and communicate over stdin/stdout using the MCP protocol
                logger.info(
                    "Stdio transport for server %s — would launch: %s %s",
                    config.server_id,
                    config.command,
                    " ".join(config.args),
                )
                # Mark as connected for now (actual stdio handling would be more complex)
                connection.is_connected = True

            self._connections[config.server_id] = connection
            logger.info(
                "Connected to MCP server: %s (%d tools discovered)",
                config.server_id,
                len(connection.tools),
            )
            return True

        except Exception as exc:
            logger.error("Failed to connect to MCP server %s: %s", config.server_id, exc)
            return False

    async def disconnect_server(self, server_id: str) -> None:
        """Disconnect from an MCP server.

        Args:
            server_id: The server to disconnect from.
        """
        connection = self._connections.pop(server_id, None)
        if connection and connection.client:
            await connection.client.aclose()
            logger.info("Disconnected from MCP server: %s", server_id)

    async def disconnect_all(self) -> None:
        """Disconnect from all MCP servers."""
        for server_id in list(self._connections.keys()):
            await self.disconnect_server(server_id)

    def list_tools(self, server_id: Optional[str] = None) -> list[MCPToolInfo]:
        """List available tools from connected MCP servers.

        Args:
            server_id: If specified, only list tools from this server.

        Returns:
            List of MCPToolInfo objects.
        """
        tools: list[MCPToolInfo] = []
        connections = (
            {server_id: self._connections[server_id]}
            if server_id and server_id in self._connections
            else self._connections
        )

        for conn in connections.values():
            if conn.is_connected:
                tools.extend(conn.tools)
        return tools

    async def call_tool(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Call a tool on an MCP server.

        Args:
            server_id: The server that provides the tool.
            tool_name: The tool to call.
            arguments: The tool arguments.

        Returns:
            The tool result as a dictionary.

        Raises:
            KeyError: If the server is not connected.
            RuntimeError: If the tool call fails.
        """
        connection = self._connections.get(server_id)
        if connection is None or not connection.is_connected:
            raise KeyError(f"Not connected to MCP server: {server_id}")

        # Verify the tool exists
        tool_names = [t.name for t in connection.tools]
        if tool_name not in tool_names:
            raise KeyError(f"Tool '{tool_name}' not found on server '{server_id}'")

        if connection.config.transport in ("http", "sse") and connection.client:
            return await self._call_tool_http(connection, tool_name, arguments)
        else:
            # Stdio transport (placeholder)
            return {"error": "Stdio transport tool calls not yet implemented"}

    async def _discover_tools_http(self, connection: MCPConnection) -> list[MCPToolInfo]:
        """Discover tools from an MCP server via HTTP.

        Uses the MCP protocol's tools/list endpoint.

        Args:
            connection: The server connection.

        Returns:
            List of discovered tools.
        """
        assert connection.client is not None

        tools: list[MCPToolInfo] = []
        try:
            # MCP protocol: POST to /tools/list
            response = await connection.client.post(
                "/tools/list",
                json={"method": "tools/list"},
                headers={"Content-Type": "application/json"},
            )
            if response.status_code == 200:
                data = response.json()
                for tool_data in data.get("tools", []):
                    tools.append(MCPToolInfo(
                        name=tool_data.get("name", ""),
                        description=tool_data.get("description", ""),
                        parameters=tool_data.get("inputSchema", {}),
                        server_id=connection.server_id,
                    ))
        except Exception as exc:
            logger.warning(
                "Failed to discover tools from %s: %s",
                connection.server_id,
                exc,
            )

        return tools

    async def _call_tool_http(
        self,
        connection: MCPConnection,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Call a tool on an MCP server via HTTP.

        Args:
            connection: The server connection.
            tool_name: The tool name.
            arguments: The tool arguments.

        Returns:
            The tool result.
        """
        assert connection.client is not None

        try:
            response = await connection.client.post(
                "/tools/call",
                json={
                    "method": "tools/call",
                    "params": {
                        "name": tool_name,
                        "arguments": arguments,
                    },
                },
                headers={"Content-Type": "application/json"},
            )
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "error": f"Tool call failed with status {response.status_code}",
                    "detail": response.text,
                }
        except Exception as exc:
            return {"error": f"Tool call failed: {exc}"}

    def get_connection_status(self) -> dict[str, Any]:
        """Get the status of all MCP server connections.

        Returns:
            Dict mapping server_id to connection info.
        """
        status: dict[str, Any] = {}
        for server_id, conn in self._connections.items():
            status[server_id] = {
                "name": conn.config.name,
                "connected": conn.is_connected,
                "transport": conn.config.transport,
                "tools_count": len(conn.tools),
            }
        return status
