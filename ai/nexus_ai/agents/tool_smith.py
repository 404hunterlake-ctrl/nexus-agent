"""ToolSmith Agent — Dynamically creates new tools.

The ToolSmithAgent generates Python code for new tools, validates it
for safety, registers the tools in the registry, and can also create
MCP servers for external tool access.
"""

from __future__ import annotations

import json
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
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolDefinition, ToolParameter, ToolRegistry
from nexus_ai.tools.dynamic import DynamicToolFactory

logger = logging.getLogger(__name__)


class ToolSmithAgent(BaseAgent):
    """Agent that dynamically creates new tools.

    Capabilities:
        - Generate Python code for new tools based on requirements
        - Validate tool code for safety and correctness
        - Register tools in the tool registry
        - Create MCP server stubs for external tool access
        - Test newly created tools
        - Update and refine existing tools

    Attributes:
        agent_type: Always AgentType.TOOL_SMITH.
    """

    agent_type = AgentType.TOOL_SMITH
    system_prompt = """\
You are the NEXUS ToolSmithAgent, an expert at creating new tools dynamically.

Your responsibilities:
1. **Tool Design**: Design tool interfaces with clear parameters and return types
2. **Code Generation**: Write Python code implementing tool logic
3. **Safety Validation**: Ensure tool code is safe (no destructive operations without safeguards)
4. **Registration**: Register tools in the NEXUS tool registry
5. **Testing**: Test newly created tools to verify correctness
6. **MCP Integration**: Create MCP server stubs for tools that need external access

Guidelines for tool creation:
- Use clear, descriptive names (snake_case)
- Provide comprehensive docstrings
- Validate all input parameters
- Handle errors gracefully with informative messages
- Use type hints for clarity
- Avoid dangerous operations (file deletion, system modification) unless explicitly requested
- Always include proper error handling and input validation
- Keep tools focused on a single responsibility

Output format for tool specifications:
```json
{
    "name": "tool_name",
    "description": "What this tool does",
    "parameters": [
        {"name": "param1", "type": "string", "description": "Parameter description", "required": true}
    ],
    "code": "def tool_name(param1):\\n    ...",
    "category": "tool_category",
    "requires_confirmation": false,
    "is_dangerous": false
}
```
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write"]

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        tool_registry: Optional[ToolRegistry] = None,
        working_memory: Optional[WorkingMemory] = None,
        short_term_memory: Optional[ShortTermMemory] = None,
        long_term_memory: Optional[LongTermMemory] = None,
    ) -> None:
        super().__init__(
            llm_client=llm_client,
            tool_registry=tool_registry,
            working_memory=working_memory,
            short_term_memory=short_term_memory,
            long_term_memory=long_term_memory,
        )
        self._factory = DynamicToolFactory(self._tool_registry)

    async def create_tool(self, description: str, category: str = "dynamic") -> ToolDefinition:
        """Create a new tool from a natural language description.

        Uses the LLM to generate tool code, validates it, and registers
        it in the tool registry.

        Args:
            description: What the tool should do.
            category: Tool category.

        Returns:
            The registered ToolDefinition.

        Raises:
            ValueError: If the generated code fails safety validation.
            RuntimeError: If the code cannot be loaded.
        """
        # Generate tool specification using LLM
        spec = await self._generate_tool_spec(description, category)

        # Create the tool via the dynamic factory
        tool = self._factory.create_tool_from_spec(spec)

        # Test the tool with a simple invocation
        await self._test_tool(tool)

        return tool

    async def _generate_tool_spec(self, description: str, category: str) -> dict[str, Any]:
        """Generate a tool specification from a description.

        Args:
            description: What the tool should do.
            category: Tool category.

        Returns:
            The tool specification dictionary.
        """
        if self._llm_client is None:
            raise RuntimeError("LLM client not configured")

        prompt = (
            f"Create a Python tool for the following purpose:\n\n{description}\n\n"
            "Output a JSON specification with this exact structure:\n"
            "```json\n"
            "{\n"
            '    "name": "tool_name",\n'
            '    "description": "Tool description",\n'
            '    "parameters": [\n'
            '        {"name": "param", "type": "string", "description": "Desc", "required": true}\n'
            "    ],\n"
            '    "code": "def tool_name(param):\\n    return result",\n'
            f'    "category": "{category}",\n'
            '    "requires_confirmation": false,\n'
            '    "is_dangerous": false\n'
            "}\n"
            "```\n\n"
            "The code must:\n"
            "- Be a standalone function with parameters matching the tool parameters\n"
            "- Return a string result\n"
            "- Include input validation and error handling\n"
            "- NOT use os.system, subprocess, eval, exec, or other dangerous operations\n"
            "- Output ONLY the JSON specification, no other text"
        )

        response = await self._llm_client.complete(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
            max_tokens=2000,
            temperature=0.3,
        )

        # Parse the JSON from the response
        content = response.content.strip()
        # Extract JSON from markdown code blocks if present
        if "```json" in content:
            start = content.index("```json") + 7
            end = content.index("```", start)
            content = content[start:end].strip()
        elif "```" in content:
            start = content.index("```") + 3
            end = content.index("```", start)
            content = content[start:end].strip()

        try:
            spec = json.loads(content)
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse tool spec JSON: %s\nContent: %s", exc, content[:500])
            raise ValueError(f"Invalid tool specification JSON: {exc}") from exc

        return spec

    async def _test_tool(self, tool: ToolDefinition) -> bool:
        """Test a newly created tool with a simple invocation.

        Args:
            tool: The tool to test.

        Returns:
            True if the test succeeded.
        """
        # Build minimal test arguments using defaults or empty strings
        test_args: dict[str, Any] = {}
        for param in tool.parameters:
            if param.default is not None:
                test_args[param.name] = param.default
            elif param.type == "string":
                test_args[param.name] = "test"
            elif param.type in ("integer", "number"):
                test_args[param.name] = 1
            elif param.type == "boolean":
                test_args[param.name] = True
            else:
                test_args[param.name] = {}

        result = await self._tool_registry.execute(tool.name, test_args)
        if result.success:
            logger.info("Tool '%s' test passed", tool.name)
        else:
            logger.warning("Tool '%s' test failed: %s", tool.name, result.error)

        return result.success

    async def create_mcp_server(self, tool_names: list[str], server_name: str = "") -> str:
        """Create an MCP server stub that exposes specified tools.

        Generates a simple Python MCP server that wraps the specified
        tools and exposes them through the MCP protocol.

        Args:
            tool_names: List of tool names to expose.
            server_name: Optional server name.

        Returns:
            The generated server code as a string.
        """
        if self._llm_client is None:
            raise RuntimeError("LLM client not configured")

        tools_desc = []
        for name in tool_names:
            tool = self._tool_registry.get(name)
            if tool:
                tools_desc.append(f"- {name}: {tool.description}")

        tools_text = "\n".join(tools_desc) if tools_desc else "No tools specified"

        prompt = (
            f"Create a Python MCP (Model Context Protocol) server that exposes these tools:\n\n"
            f"{tools_text}\n\n"
            f"Server name: {server_name or 'nexus-custom-server'}\n\n"
            "The server should:\n"
            "1. Use the MCP Python SDK\n"
            "2. Implement the tools/list and tools/call endpoints\n"
            "3. Handle tool execution with proper error handling\n"
            "4. Support HTTP/SSE transport\n"
            "Output only the complete Python code for the server."
        )

        response = await self._llm_client.complete(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
            max_tokens=3000,
            temperature=0.3,
        )

        return response.content
