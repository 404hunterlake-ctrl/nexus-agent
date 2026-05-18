"""MCP Server Discovery — Find and auto-configure MCP servers.

Discovers MCP servers from various sources:
    - Configuration files (mcp-servers.json)
    - Environment variables
    - Well-known URLs
    - Local service discovery
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

import httpx

from nexus_ai.mcp.client import MCPServerConfig

logger = logging.getLogger(__name__)

# Default search paths for MCP server configuration files
CONFIG_SEARCH_PATHS = [
    "./mcp-servers.json",
    "./config/mcp-servers.json",
    os.path.expanduser("~/.nexus/mcp-servers.json"),
    "/etc/nexus/mcp-servers.json",
]


class MCPDiscovery:
    """Discovers MCP servers from configuration and network sources.

    Searches for MCP server configurations from files, environment
    variables, and network discovery, returning MCPServerConfig objects
    that can be used to establish connections.

    Usage:
        discovery = MCPDiscovery()
        configs = discovery.discover()
        for config in configs:
            await mcp_client.connect_server(config)
    """

    def __init__(self, custom_config_path: Optional[str] = None) -> None:
        self._custom_config_path = custom_config_path

    def discover(self) -> list[MCPServerConfig]:
        """Discover all available MCP server configurations.

        Checks configuration files, environment variables, and
        attempts network discovery for local MCP servers.

        Returns:
            List of MCPServerConfig objects.
        """
        configs: list[MCPServerConfig] = []
        seen_ids: set[str] = set()

        # 1. Configuration files
        for config in self._discover_from_files():
            if config.server_id not in seen_ids:
                configs.append(config)
                seen_ids.add(config.server_id)

        # 2. Environment variables
        for config in self._discover_from_env():
            if config.server_id not in seen_ids:
                configs.append(config)
                seen_ids.add(config.server_id)

        # 3. Well-known local services (synchronous check)
        for config in self._discover_well_known():
            if config.server_id not in seen_ids:
                configs.append(config)
                seen_ids.add(config.server_id)

        logger.info("Discovered %d MCP server configurations", len(configs))
        return configs

    def _discover_from_files(self) -> list[MCPServerConfig]:
        """Discover MCP servers from configuration files.

        Returns:
            List of server configurations.
        """
        configs: list[MCPServerConfig] = []
        search_paths = list(CONFIG_SEARCH_PATHS)
        if self._custom_config_path:
            search_paths.insert(0, self._custom_config_path)

        for path_str in search_paths:
            path = Path(path_str)
            if not path.exists():
                continue

            try:
                with open(path) as f:
                    data = json.load(f)

                servers = data.get("servers", data.get("mcpServers", []))
                if isinstance(servers, dict):
                    # Handle dict format: {"server-name": {...}, ...}
                    for name, server_data in servers.items():
                        config = self._parse_server_config(name, server_data)
                        if config:
                            configs.append(config)
                elif isinstance(servers, list):
                    # Handle list format: [{...}, ...]
                    for server_data in servers:
                        name = server_data.get("name", server_data.get("id", "unknown"))
                        config = self._parse_server_config(name, server_data)
                        if config:
                            configs.append(config)

                logger.info("Loaded MCP servers from %s", path)
                break  # Use the first found config file

            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Failed to read MCP config from %s: %s", path, exc)

        return configs

    def _discover_from_env(self) -> list[MCPServerConfig]:
        """Discover MCP servers from environment variables.

        Looks for NEXUS_MCP_SERVER_<N>_<FIELD> pattern.

        Returns:
            List of server configurations.
        """
        configs: list[MCPServerConfig] = []
        index = 0

        while True:
            prefix = f"NEXUS_MCP_SERVER_{index}_"
            name = os.environ.get(f"{prefix}NAME")
            if name is None:
                break

            config = MCPServerConfig(
                server_id=os.environ.get(f"{prefix}ID", f"mcp-env-{index}"),
                name=name,
                url=os.environ.get(f"{prefix}URL", ""),
                command=os.environ.get(f"{prefix}COMMAND", ""),
                transport=os.environ.get(f"{prefix}TRANSPORT", "http"),
                enabled=os.environ.get(f"{prefix}ENABLED", "true").lower() == "true",
            )
            configs.append(config)
            index += 1

        return configs

    def _discover_well_known(self) -> list[MCPServerConfig]:
        """Check for well-known local MCP services.

        Looks for common local MCP server ports and paths.

        Returns:
            List of discovered server configurations.
        """
        configs: list[MCPServerConfig] = []
        well_known = [
            ("localhost-filesystem", "Local Filesystem MCP", "http://localhost:3001"),
            ("localhost-github", "GitHub MCP", "http://localhost:3002"),
            ("localhost-postgres", "PostgreSQL MCP", "http://localhost:3003"),
            ("localhost-brave-search", "Brave Search MCP", "http://localhost:3004"),
        ]

        for server_id, name, url in well_known:
            try:
                with httpx.Client(timeout=2.0) as client:
                    response = client.get(f"{url}/health")
                    if response.status_code == 200:
                        configs.append(MCPServerConfig(
                            server_id=server_id,
                            name=name,
                            url=url,
                            transport="http",
                        ))
                        logger.info("Discovered MCP server at %s", url)
            except (httpx.ConnectError, httpx.TimeoutException):
                pass  # Server not running — skip silently

        return configs

    @staticmethod
    def _parse_server_config(name: str, data: dict[str, Any]) -> Optional[MCPServerConfig]:
        """Parse a server configuration from a dict.

        Args:
            name: The server name/identifier.
            data: The configuration data.

        Returns:
            An MCPServerConfig, or None if invalid.
        """
        if not isinstance(data, dict):
            return None

        # Determine transport from available fields
        url = data.get("url", "")
        command = data.get("command", "")
        transport = data.get("transport", "http" if url else "stdio" if command else "http")

        # Parse environment variables
        env_data = data.get("env", {})
        env = {k: str(v) for k, v in env_data.items()} if isinstance(env_data, dict) else {}

        return MCPServerConfig(
            server_id=data.get("id", name.lower().replace(" ", "-")),
            name=data.get("name", name),
            url=url,
            command=command,
            args=data.get("args", []),
            env=env,
            transport=transport,
            enabled=data.get("enabled", True),
        )
