"""Tool Registry — Register, discover, and execute tools.

The tool registry is a central catalog of all available tools that agents
can invoke. Tools are registered with their name, description, parameter
schema, and execution function. The registry supports both synchronous
and asynchronous tool execution.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Optional, Union

logger = logging.getLogger(__name__)

# Type alias for tool execution functions
ToolExecutor = Union[
    Callable[..., Any],
    Callable[..., Coroutine[Any, Any, Any]],
]


@dataclass
class ToolParameter:
    """Definition of a single tool parameter.

    Attributes:
        name: The parameter name.
        type: The JSON Schema type (string, number, integer, boolean, array, object).
        description: Human-readable description of the parameter.
        required: Whether the parameter is required.
        default: Default value for optional parameters.
        enum: List of allowed values, if applicable.
    """

    name: str
    type: str = "string"
    description: str = ""
    required: bool = True
    default: Any = None
    enum: Optional[list[str]] = None


@dataclass
class ToolDefinition:
    """Complete definition of a tool.

    Attributes:
        name: Unique tool name (e.g., "calculator", "file_read").
        description: Human-readable description of what the tool does.
        parameters: List of parameter definitions.
        executor: The callable that implements the tool logic.
        category: Category for grouping (e.g., "math", "file", "web").
        requires_confirmation: Whether user confirmation is needed before execution.
        is_dangerous: Whether the tool can cause side effects (destructive ops).
        timeout_seconds: Maximum execution time before timeout.
    """

    name: str
    description: str
    parameters: list[ToolParameter] = field(default_factory=list)
    executor: Optional[ToolExecutor] = None
    category: str = "general"
    requires_confirmation: bool = False
    is_dangerous: bool = False
    timeout_seconds: int = 30

    def to_openai_function(self) -> dict[str, Any]:
        """Convert to OpenAI function calling format.

        Returns:
            A dict in the OpenAI tool/function format.
        """
        properties: dict[str, Any] = {}
        required: list[str] = []

        for param in self.parameters:
            prop: dict[str, Any] = {
                "type": param.type,
                "description": param.description,
            }
            if param.enum:
                prop["enum"] = param.enum
            if param.default is not None:
                prop["default"] = param.default
            properties[param.name] = prop

            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }

    def validate_args(self, args: dict[str, Any]) -> list[str]:
        """Validate tool arguments against the parameter definitions.

        Args:
            args: The arguments to validate.

        Returns:
            List of validation error messages (empty if valid).
        """
        errors: list[str] = []

        # Check required parameters
        required_names = {p.name for p in self.parameters if p.required}
        missing = required_names - set(args.keys())
        if missing:
            errors.append(f"Missing required parameters: {', '.join(sorted(missing))}")

        # Check for unknown parameters
        known_names = {p.name for p in self.parameters}
        unknown = set(args.keys()) - known_names
        if unknown:
            errors.append(f"Unknown parameters: {', '.join(sorted(unknown))}")

        # Check enum constraints
        param_map = {p.name: p for p in self.parameters}
        for name, value in args.items():
            param = param_map.get(name)
            if param and param.enum and value not in param.enum:
                errors.append(
                    f"Parameter '{name}' value '{value}' not in allowed values: {param.enum}"
                )

        return errors


@dataclass
class ToolResult:
    """Result of a tool execution.

    Attributes:
        success: Whether the execution succeeded.
        output: The result output (string or structured data).
        error: Error message if the execution failed.
        execution_time_ms: Wall-clock execution time in milliseconds.
        artifacts: File paths or other artifacts produced.
    """

    success: bool
    output: Any = ""
    error: Optional[str] = None
    execution_time_ms: float = 0.0
    artifacts: list[str] = field(default_factory=list)


class ToolRegistry:
    """Central registry for managing and executing tools.

    Provides tool registration, discovery, validation, and execution
    for the agent system. Supports both sync and async executors.

    Usage:
        registry = ToolRegistry()
        registry.register(ToolDefinition(
            name="calculator",
            description="Evaluate a math expression",
            parameters=[ToolParameter(name="expression", type="string", description="Math expression")],
            executor=lambda expr: eval(expr),
        ))
        result = await registry.execute("calculator", {"expression": "2+2"})
    """

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Register a tool in the registry.

        If a tool with the same name already exists, it is replaced.

        Args:
            tool: The tool definition to register.

        Raises:
            ValueError: If the tool has no name.
        """
        if not tool.name:
            raise ValueError("Tool must have a name")
        self._tools[tool.name] = tool
        logger.info("Registered tool: %s (%s)", tool.name, tool.category)

    def unregister(self, name: str) -> bool:
        """Remove a tool from the registry.

        Args:
            name: The tool name to remove.

        Returns:
            True if the tool was found and removed.
        """
        if name in self._tools:
            del self._tools[name]
            logger.info("Unregistered tool: %s", name)
            return True
        return False

    def get(self, name: str) -> Optional[ToolDefinition]:
        """Get a tool definition by name.

        Args:
            name: The tool name.

        Returns:
            The ToolDefinition if found, None otherwise.
        """
        return self._tools.get(name)

    def list_tools(
        self,
        category: Optional[str] = None,
        include_dangerous: bool = True,
    ) -> list[ToolDefinition]:
        """List all registered tools, optionally filtered.

        Args:
            category: Filter by category.
            include_dangerous: Whether to include dangerous tools.

        Returns:
            List of tool definitions.
        """
        tools = list(self._tools.values())
        if category:
            tools = [t for t in tools if t.category == category]
        if not include_dangerous:
            tools = [t for t in tools if not t.is_dangerous]
        return sorted(tools, key=lambda t: t.name)

    def get_openai_tools(self, category: Optional[str] = None) -> list[dict[str, Any]]:
        """Get all tools in OpenAI function calling format.

        Args:
            category: Optional category filter.

        Returns:
            List of tool definitions in OpenAI format.
        """
        return [t.to_openai_function() for t in self.list_tools(category=category)]

    async def execute(self, name: str, args: dict[str, Any]) -> ToolResult:
        """Execute a tool by name with the given arguments.

        Supports both synchronous and asynchronous executors. Validates
        arguments before execution and enforces timeouts.

        Args:
            name: The tool name to execute.
            args: The arguments to pass to the tool.

        Returns:
            A ToolResult with the execution outcome.

        Raises:
            KeyError: If the tool is not found.
        """
        import time

        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(
                success=False,
                error=f"Tool not found: {name}",
            )

        # Validate arguments
        errors = tool.validate_args(args)
        if errors:
            return ToolResult(
                success=False,
                error=f"Validation errors: {'; '.join(errors)}",
            )

        if tool.executor is None:
            return ToolResult(
                success=False,
                error=f"Tool '{name}' has no executor",
            )

        start_time = time.monotonic()
        try:
            # Handle async vs sync executors
            if asyncio.iscoroutinefunction(tool.executor):
                output = await asyncio.wait_for(
                    tool.executor(**args),
                    timeout=tool.timeout_seconds,
                )
            else:
                output = await asyncio.wait_for(
                    asyncio.get_running_loop().run_in_executor(
                        None, lambda: tool.executor(**args)
                    ),
                    timeout=tool.timeout_seconds,
                )

            elapsed_ms = (time.monotonic() - start_time) * 1000
            return ToolResult(
                success=True,
                output=str(output) if not isinstance(output, (dict, list)) else output,
                execution_time_ms=elapsed_ms,
            )

        except asyncio.TimeoutError:
            elapsed_ms = (time.monotonic() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Tool '{name}' timed out after {tool.timeout_seconds}s",
                execution_time_ms=elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = (time.monotonic() - start_time) * 1000
            logger.error("Tool '%s' execution error: %s", name, exc)
            return ToolResult(
                success=False,
                error=f"Execution error: {exc}",
                execution_time_ms=elapsed_ms,
            )

    @property
    def size(self) -> int:
        """Number of registered tools."""
        return len(self._tools)

    def summary(self) -> dict[str, Any]:
        """Return a summary of the registry."""
        categories: dict[str, int] = {}
        for tool in self._tools.values():
            categories[tool.category] = categories.get(tool.category, 0) + 1
        return {
            "total_tools": self.size,
            "categories": categories,
        }
