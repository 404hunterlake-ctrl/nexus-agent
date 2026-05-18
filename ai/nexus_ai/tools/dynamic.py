"""Dynamic Tool Creation — Generate and load tools at runtime.

The DynamicToolFactory allows agents (particularly ToolSmith) to create
new tools on the fly by generating Python code and loading it into the
tool registry. This enables the system to extend its capabilities
dynamically based on user needs.
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import tempfile
import textwrap
from typing import Any, Optional

from nexus_ai.tools.registry import ToolDefinition, ToolParameter, ToolRegistry

logger = logging.getLogger(__name__)


# Template for generating a new tool module
TOOL_MODULE_TEMPLATE = '''\
"""
Auto-generated tool module: {module_name}
Created by: NEXUS ToolSmith
Description: {description}
"""

from __future__ import annotations


def {function_name}({parameters}) -> str:
    """{docstring}"""
{body}
'''


class DynamicToolFactory:
    """Factory for creating and loading tools dynamically.

    Generates Python code for new tools, validates it for safety,
    and registers the resulting tool in the tool registry.

    Usage:
        factory = DynamicToolFactory(registry)
        tool = factory.create_tool(
            name="weather_lookup",
            description="Look up current weather for a city",
            parameters=[ToolParameter(name="city", type="string", description="City name")],
            code='import httpx\\nresp = httpx.get(f"https://wttr.in/{city}?format=3")\\nreturn resp.text',
        )
    """

    # Patterns that are not allowed in dynamic tool code
    BLOCKED_PATTERNS = [
        "os.system",
        "subprocess.Popen",
        "subprocess.call",
        "subprocess.run",
        "shutil.rmtree",
        "ctypes.",
        "__import__",
        "exec(",
        "eval(",
        "compile(",
        "open('/etc/",
        "open('/root/",
        "os.remove",
        "os.unlink",
    ]

    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry
        self._generated_dir = tempfile.mkdtemp(prefix="nexus_tools_")
        self._generated_modules: list[str] = []

    def create_tool(
        self,
        name: str,
        description: str,
        parameters: list[ToolParameter],
        code: str,
        category: str = "dynamic",
        requires_confirmation: bool = False,
        is_dangerous: bool = False,
        timeout_seconds: int = 30,
    ) -> ToolDefinition:
        """Create a new tool from generated code.

        Validates the code for safety, wraps it in a proper module,
        loads it, and registers it in the tool registry.

        Args:
            name: Unique tool name.
            description: Tool description.
            parameters: Tool parameters.
            code: Python code implementing the tool logic. The code
                should reference parameters by name and return a string.
            category: Tool category.
            requires_confirmation: Whether confirmation is needed.
            is_dangerous: Whether the tool is potentially dangerous.
            timeout_seconds: Execution timeout.

        Returns:
            The registered ToolDefinition.

        Raises:
            ValueError: If the code fails safety validation.
            RuntimeError: If the code cannot be loaded.
        """
        # Safety validation
        safety_errors = self._validate_safety(code)
        if safety_errors:
            raise ValueError(f"Code safety validation failed: {'; '.join(safety_errors)}")

        # Generate the executor function
        function_name = self._sanitize_function_name(name)
        param_str = ", ".join(p.name for p in parameters)

        # Wrap the code into a function body
        indented_code = textwrap.indent(code, "    ")
        # If the code uses bare 'return', wrap it properly
        if "return " not in indented_code and "return\n" not in indented_code:
            indented_code = indented_code.rstrip() + "\n    return str(result) if 'result' in dir() else ''"

        module_code = TOOL_MODULE_TEMPLATE.format(
            module_name=f"tool_{name}",
            description=description,
            function_name=function_name,
            parameters=param_str,
            docstring=description,
            body=indented_code,
        )

        # Write to a temporary module file
        module_path = os.path.join(self._generated_dir, f"tool_{name}.py")
        with open(module_path, "w") as f:
            f.write(module_code)

        # Load the module
        try:
            spec = importlib.util.spec_from_file_location(f"dynamic_tool_{name}", module_path)
            if spec is None or spec.loader is None:
                raise RuntimeError(f"Could not create module spec for tool '{name}'")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as exc:
            raise RuntimeError(f"Failed to load dynamic tool '{name}': {exc}") from exc

        # Get the executor function
        executor = getattr(module, function_name, None)
        if executor is None:
            raise RuntimeError(f"Function '{function_name}' not found in generated module")

        # Create and register the tool
        tool = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            executor=executor,
            category=category,
            requires_confirmation=requires_confirmation,
            is_dangerous=is_dangerous,
            timeout_seconds=timeout_seconds,
        )
        self._registry.register(tool)
        self._generated_modules.append(module_path)

        logger.info("Created dynamic tool: %s", name)
        return tool

    def create_tool_from_spec(
        self,
        spec: dict[str, Any],
    ) -> ToolDefinition:
        """Create a tool from a JSON-like specification.

        The spec should include: name, description, parameters, code,
        and optional category/requires_confirmation/is_dangerous fields.

        Args:
            spec: The tool specification dictionary.

        Returns:
            The registered ToolDefinition.
        """
        params = [
            ToolParameter(
                name=p["name"],
                type=p.get("type", "string"),
                description=p.get("description", ""),
                required=p.get("required", True),
                default=p.get("default"),
            )
            for p in spec.get("parameters", [])
        ]

        return self.create_tool(
            name=spec["name"],
            description=spec.get("description", ""),
            parameters=params,
            code=spec.get("code", "return ''"),
            category=spec.get("category", "dynamic"),
            requires_confirmation=spec.get("requires_confirmation", False),
            is_dangerous=spec.get("is_dangerous", False),
            timeout_seconds=spec.get("timeout_seconds", 30),
        )

    def _validate_safety(self, code: str) -> list[str]:
        """Validate code for potentially dangerous patterns.

        Args:
            code: The Python code to validate.

        Returns:
            List of validation error messages.
        """
        errors: list[str] = []
        for pattern in self.BLOCKED_PATTERNS:
            if pattern in code:
                errors.append(f"Blocked pattern found: '{pattern}'")
        return errors

    @staticmethod
    def _sanitize_function_name(name: str) -> str:
        """Convert a tool name to a valid Python function name.

        Args:
            name: The tool name.

        Returns:
            A valid Python identifier.
        """
        # Replace non-alphanumeric characters with underscores
        sanitized = "".join(c if c.isalnum() else "_" for c in name)
        # Ensure it starts with a letter
        if sanitized and not sanitized[0].isalpha():
            sanitized = "tool_" + sanitized
        return sanitized or "tool_unnamed"

    def cleanup(self) -> None:
        """Remove all generated module files."""
        for path in self._generated_modules:
            try:
                os.unlink(path)
            except OSError:
                pass
        try:
            os.rmdir(self._generated_dir)
        except OSError:
            pass
        self._generated_modules.clear()
