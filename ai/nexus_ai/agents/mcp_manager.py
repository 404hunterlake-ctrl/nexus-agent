"""MCP Manager Agent — Manages MCP server connections and tool invocation.

The MCPManagerAgent discovers MCP servers, establishes connections,
and translates agent requests into MCP protocol calls. It manages
the lifecycle of MCP connections and provides a unified interface
for accessing MCP-provided tools.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import AgentType  # noqa: E402

from nexus_ai.agents.base import BaseAgent
from nexus_ai.llm.client import LLMClient
from nexus_ai.mcp.client import MCPClient, MCPServerConfig, MCPToolInfo
from nexus_ai.mcp.discovery import MCPDiscovery
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class MCPManagerAgent(BaseAgent):
    """Agent that manages MCP server connections and tool invocation.

    Capabilities:
        - Discover MCP servers from configuration and network
        - Connect to and manage MCP server connections
        - List available tools from connected servers
        - Execute tool calls through the MCP protocol
        - Monitor connection health
        - Handle server reconnection

    Attributes:
        agent_type: Always AgentType.MCP_MANAGER.
    """

    agent_type = AgentType.MCP_MANAGER
    system_prompt = """\
You are the NEXUS MCPManagerAgent, responsible for managing Model Context Protocol (MCP) server connections.

Your responsibilities:
1. **Discovery**: Find MCP servers from configuration files, environment variables, and network scanning
2. **Connection**: Establish and maintain connections to MCP servers
3. **Tool Management**: Discover and catalog tools provided by MCP servers
4. **Execution**: Route tool calls to the appropriate MCP server
5. **Monitoring**: Track connection health and handle reconnection
6. **Integration**: Bridge MCP tools into the NEXUS tool registry

Guidelines:
- Always check connection status before executing tool calls
- Handle connection failures gracefully with proper error messages
- Log connection events for debugging
- Prefer HTTP transport over stdio when both are available
- Validate tool arguments before sending to MCP servers
"""

    available_tools = ["http_request", "shell_execute"]

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        tool_registry: Optional[ToolRegistry] = None,
        working_memory: Optional[WorkingMemory] = None,
        short_term_memory: Optional[ShortTermMemory] = None,
        long_term_memory: Optional[LongTermMemory] = None,
        mcp_client: Optional[MCPClient] = None,
    ) -> None:
        super().__init__(
            llm_client=llm_client,
            tool_registry=tool_registry,
            working_memory=working_memory,
            short_term_memory=short_term_memory,
            long_term_memory=long_term_memory,
        )
        self._mcp_client = mcp_client or MCPClient()
        self._discovery = MCPDiscovery()

    async def discover_servers(self) -> list[MCPServerConfig]:
        """Discover available MCP servers.

        Returns:
            List of discovered server configurations.
        """
        configs = self._discovery.discover()
        logger.info("Discovered %d MCP server configurations", len(configs))

        # Store discovered servers in working memory
        for config in configs:
            self._working_memory.store(
                f"mcp_server_{config.server_id}",
                {
                    "id": config.server_id,
                    "name": config.name,
                    "url": config.url,
                    "transport": config.transport,
                },
                entry_type="mcp_server",
            )

        return configs

    async def connect_server(self, config: MCPServerConfig) -> bool:
        """Connect to an MCP server.

        Args:
            config: The server configuration.

        Returns:
            True if connection succeeded.
        """
        success = await self._mcp_client.connect_server(config)
        if success:
            logger.info("Connected to MCP server: %s", config.server_id)

            # Register discovered tools in the main tool registry
            tools = self._mcp_client.list_tools(server_id=config.server_id)
            for mcp_tool in tools:
                self._register_mcp_tool(mcp_tool, config.server_id)

        return success

    async def connect_all_discovered(self) -> dict[str, bool]:
        """Connect to all discovered MCP servers.

        Returns:
            Dict mapping server_id to connection success status.
        """
        configs = self.discover_servers()
        results: dict[str, bool] = {}

        for config in configs:
            if config.enabled:
                results[config.server_id] = await self.connect_server(config)
            else:
                results[config.server_id] = False
                logger.info("Skipping disabled MCP server: %s", config.server_id)

        return results

    async def call_mcp_tool(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Call a tool on an MCP server.

        Args:
            server_id: The server that provides the tool.
            tool_name: The tool name.
            arguments: The tool arguments.

        Returns:
            The tool result dictionary.
        """
        try:
            result = await self._mcp_client.call_tool(server_id, tool_name, arguments)
            logger.info(
                "MCP tool call: %s/%s -> %s",
                server_id,
                tool_name,
                "success" if "error" not in result else "error",
            )
            return result
        except Exception as exc:
            logger.error("MCP tool call failed: %s/%s: %s", server_id, tool_name, exc)
            return {"error": str(exc)}

    def list_available_tools(self) -> list[MCPToolInfo]:
        """List all tools from connected MCP servers.

        Returns:
            List of MCPToolInfo objects.
        """
        return self._mcp_client.list_tools()

    def get_connection_status(self) -> dict[str, Any]:
        """Get the status of all MCP connections.

        Returns:
            Connection status dictionary.
        """
        return self._mcp_client.get_connection_status()

    async def disconnect_all(self) -> None:
        """Disconnect from all MCP servers."""
        await self._mcp_client.disconnect_all()
        logger.info("Disconnected from all MCP servers")

    def _register_mcp_tool(self, mcp_tool: MCPToolInfo, server_id: str) -> None:
        """Register an MCP tool in the main tool registry.

        Creates a wrapper function that routes the tool call through
        the MCP client.

        Args:
            mcp_tool: The MCP tool info.
            server_id: The server providing this tool.
        """
        from nexus_ai.tools.registry import ToolDefinition, ToolParameter

        # Parse parameters from JSON Schema
        parameters: list[ToolParameter] = []
        properties = mcp_tool.parameters.get("properties", {})
        required = mcp_tool.parameters.get("required", [])

        for param_name, param_schema in properties.items():
            param_type = self._map_json_schema_type(param_schema.get("type", "string"))
            param_desc = param_schema.get("description", "")
            parameters.append(ToolParameter(
                name=param_name,
                type=param_type,
                description=param_desc,
                required=param_name in required,
            ))

        # Create a wrapper executor that calls through MCP
        mcp_client_ref = self._mcp_client
        tool_server_id = server_id
        tool_name = mcp_tool.name

        async def mcp_executor(**kwargs: Any) -> str:
            """Execute a tool call through the MCP protocol."""
            try:
                result = await mcp_client_ref.call_tool(tool_server_id, tool_name, kwargs)
                import json
                return json.dumps(result, indent=2, default=str)
            except Exception as exc:
                return f"Error: {exc}"

        tool_def = ToolDefinition(
            name=f"mcp_{server_id}_{mcp_tool.name}",
            description=f"[MCP:{server_id}] {mcp_tool.description}",
            parameters=parameters,
            executor=mcp_executor,
            category="mcp",
        )

        if self._tool_registry:
            self._tool_registry.register(tool_def)
            logger.debug("Registered MCP tool: %s", tool_def.name)

    @staticmethod
    def _map_json_schema_type(schema_type: str) -> str:
        """Map JSON Schema types to tool parameter types.

        Args:
            schema_type: The JSON Schema type string.

        Returns:
            The corresponding tool parameter type.
        """
        type_mapping = {
            "string": "string",
            "number": "number",
            "integer": "integer",
            "boolean": "boolean",
            "array": "array",
            "object": "object",
        }
        return type_mapping.get(schema_type, "string")
