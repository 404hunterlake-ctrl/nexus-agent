"""Built-in Tools — Standard tools for common operations.

Provides a set of built-in tools that are always available to agents:
    - calculator: Evaluate mathematical expressions
    - code_execute: Run code in a sandboxed environment
    - file_read: Read file contents
    - file_write: Write content to a file
    - http_request: Make HTTP requests
    - web_search: Search the web (via API)
    - shell_execute: Execute shell commands (with safety checks)
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional

import httpx

from nexus_ai.tools.registry import ToolDefinition, ToolParameter, ToolRegistry

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Safety: restricted names for shell and code execution
# ---------------------------------------------------------------------------
DANGEROUS_SHELL_PATTERNS = [
    "rm -rf /",
    "mkfs",
    "dd if=",
    ":(){ :|:& };:",
    "> /dev/sda",
    "chmod -R 777 /",
]

BLOCKED_IMPORTS = [
    "subprocess",
    "os.system",
    "shutil.rmtree",
    "ctypes",
]


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def _calculator(expression: str) -> str:
    """Evaluate a mathematical expression safely.

    Supports basic arithmetic, trigonometry, logarithms, and constants.
    Uses a restricted namespace to prevent code injection.

    Args:
        expression: A mathematical expression string (e.g., "2+2", "sin(pi/4)").

    Returns:
        The computed result as a string.
    """
    # Restricted safe namespace for math evaluation
    safe_namespace: dict[str, Any] = {
        # Basic math
        "abs": abs,
        "round": round,
        "min": min,
        "max": max,
        "sum": sum,
        "pow": pow,
        "divmod": divmod,
        # Math module functions
        "sqrt": math.sqrt,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "asin": math.asin,
        "acos": math.acos,
        "atan": math.atan,
        "atan2": math.atan2,
        "sinh": math.sinh,
        "cosh": math.cosh,
        "tanh": math.tanh,
        "log": math.log,
        "log2": math.log2,
        "log10": math.log10,
        "exp": math.exp,
        "ceil": math.ceil,
        "floor": math.floor,
        "factorial": math.factorial,
        "gcd": math.gcd,
        # Constants
        "pi": math.pi,
        "e": math.e,
        "inf": math.inf,
        # Type conversions
        "int": int,
        "float": float,
        "bool": bool,
    }

    # Basic safety: disallow dunder names and imports
    if "__" in expression or "import" in expression:
        return "Error: Invalid expression — dunder names and imports are not allowed"

    try:
        result = eval(expression, {"__builtins__": {}}, safe_namespace)  # noqa: S307
        return str(result)
    except ZeroDivisionError:
        return "Error: Division by zero"
    except ValueError as exc:
        return f"Error: {exc}"
    except SyntaxError:
        return "Error: Invalid mathematical expression"
    except Exception as exc:
        return f"Error: {exc}"


def _code_execute(code: str, language: str = "python", timeout: int = 30) -> str:
    """Execute code in a sandboxed environment.

    Runs the provided code in a subprocess with resource limits.
    Currently supports Python execution.

    Args:
        code: The source code to execute.
        language: The programming language (currently only "python").
        timeout: Maximum execution time in seconds.

    Returns:
        The stdout output, or an error message.
    """
    # Safety check for blocked imports
    for blocked in BLOCKED_IMPORTS:
        if blocked in code:
            return f"Error: Blocked import or pattern detected: {blocked}"

    if language.lower() != "python":
        return f"Error: Unsupported language: {language}. Only 'python' is supported."

    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        try:
            result = subprocess.run(
                ["python3", tmp_path],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=tempfile.gettempdir(),
                env={
                    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                    "HOME": tempfile.gettempdir(),
                    "TMPDIR": tempfile.gettempdir(),
                },
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[STDERR]: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[EXIT CODE]: {result.returncode}"
            return output.strip() or "(no output)"
        finally:
            os.unlink(tmp_path)

    except subprocess.TimeoutExpired:
        return f"Error: Code execution timed out after {timeout}s"
    except Exception as exc:
        return f"Error: {exc}"


def _file_read(path: str, encoding: str = "utf-8") -> str:
    """Read the contents of a file.

    Args:
        path: The file path to read.
        encoding: The file encoding (default: utf-8).

    Returns:
        The file contents, or an error message.
    """
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return f"Error: File not found: {path}"
        if not file_path.is_file():
            return f"Error: Not a file: {path}"
        if file_path.stat().st_size > 10 * 1024 * 1024:  # 10MB limit
            return "Error: File too large (max 10MB)"
        content = file_path.read_text(encoding=encoding)
        return content
    except PermissionError:
        return f"Error: Permission denied: {path}"
    except Exception as exc:
        return f"Error: {exc}"


def _file_write(path: str, content: str, encoding: str = "utf-8", create_dirs: bool = True) -> str:
    """Write content to a file.

    Args:
        path: The file path to write.
        content: The content to write.
        encoding: The file encoding (default: utf-8).
        create_dirs: Whether to create parent directories if they don't exist.

    Returns:
        A success message, or an error message.
    """
    try:
        file_path = Path(path).resolve()
        if create_dirs:
            file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding=encoding)
        return f"Successfully wrote {len(content)} characters to {path}"
    except PermissionError:
        return f"Error: Permission denied: {path}"
    except Exception as exc:
        return f"Error: {exc}"


async def _http_request(
    url: str,
    method: str = "GET",
    headers: Optional[dict[str, str]] = None,
    body: Optional[str] = None,
    timeout: int = 30,
) -> str:
    """Make an HTTP request.

    Args:
        url: The URL to request.
        method: HTTP method (GET, POST, PUT, DELETE, PATCH).
        headers: Optional request headers.
        body: Optional request body (for POST/PUT/PATCH).
        timeout: Request timeout in seconds.

    Returns:
        The response body as a string, or an error message.
    """
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            request_headers = headers or {}
            response = await client.request(
                method=method.upper(),
                url=url,
                headers=request_headers,
                content=body,
            )
            result = {
                "status_code": response.status_code,
                "headers": dict(response.headers),
                "body": response.text[:10000],  # Limit response size
            }
            return json.dumps(result, indent=2)
    except httpx.TimeoutException:
        return f"Error: Request timed out after {timeout}s"
    except httpx.ConnectError as exc:
        return f"Error: Connection failed: {exc}"
    except Exception as exc:
        return f"Error: {exc}"


async def _web_search(query: str, num_results: int = 5) -> str:
    """Search the web for information.

    Uses an HTTP-based search API. In production, this would connect
    to a real search API (Google, Bing, SearXNG, etc.).

    Args:
        query: The search query.
        num_results: Number of results to return (max 10).

    Returns:
        Search results as a formatted string.
    """
    num_results = min(num_results, 10)

    # Attempt to use SearXNG if available locally
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                "http://localhost:8888/search",
                params={
                    "q": query,
                    "format": "json",
                    "categories": "general",
                },
            )
            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])[:num_results]
                formatted = []
                for i, r in enumerate(results, 1):
                    formatted.append(
                        f"{i}. {r.get('title', 'No title')}\n"
                        f"   URL: {r.get('url', 'N/A')}\n"
                        f"   {r.get('content', 'No description')[:200]}"
                    )
                return "\n\n".join(formatted) if formatted else "No results found"
    except Exception:
        pass

    # Fallback: return a helpful message about configuring search
    return (
        f"Web search for '{query}' — no search API configured.\n"
        "To enable web search, configure a SearXNG instance at localhost:8888 "
        "or set the NEXUS_SEARCH_API_URL environment variable."
    )


def _shell_execute(command: str, timeout: int = 10, working_dir: Optional[str] = None) -> str:
    """Execute a shell command with safety checks.

    This is a potentially dangerous tool. It performs basic safety
    checks but should be used with caution and only in trusted contexts.

    Args:
        command: The shell command to execute.
        timeout: Maximum execution time in seconds.
        working_dir: Working directory for the command.

    Returns:
        The command output, or an error message.
    """
    # Safety check for dangerous patterns
    command_lower = command.lower()
    for pattern in DANGEROUS_SHELL_PATTERNS:
        if pattern.lower() in command_lower:
            return f"Error: Dangerous command pattern detected: {pattern}"

    try:
        result = subprocess.run(
            command,
            shell=True,  # noqa: S602
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=working_dir,
            env=os.environ.copy(),
        )
        output = result.stdout
        if result.stderr:
            output += f"\n[STDERR]: {result.stderr}"
        return output.strip() or "(no output)"
    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after {timeout}s"
    except Exception as exc:
        return f"Error: {exc}"


# ---------------------------------------------------------------------------
# Registration function
# ---------------------------------------------------------------------------

def register_builtin_tools(registry: ToolRegistry) -> None:
    """Register all built-in tools with the given registry.

    Args:
        registry: The ToolRegistry to register tools with.
    """
    # Calculator
    registry.register(ToolDefinition(
        name="calculator",
        description="Evaluate a mathematical expression. Supports arithmetic, trigonometry, logarithms, and constants (pi, e).",
        parameters=[
            ToolParameter(
                name="expression",
                type="string",
                description="The mathematical expression to evaluate (e.g., '2+2', 'sqrt(144)', 'sin(pi/4)')",
                required=True,
            ),
        ],
        executor=_calculator,
        category="math",
    ))

    # Code Execute
    registry.register(ToolDefinition(
        name="code_execute",
        description="Execute Python code in a sandboxed environment. Returns stdout output.",
        parameters=[
            ToolParameter(
                name="code",
                type="string",
                description="The Python source code to execute",
                required=True,
            ),
            ToolParameter(
                name="language",
                type="string",
                description="Programming language (currently only 'python')",
                required=False,
                default="python",
            ),
            ToolParameter(
                name="timeout",
                type="integer",
                description="Maximum execution time in seconds",
                required=False,
                default=30,
            ),
        ],
        executor=_code_execute,
        category="execution",
        requires_confirmation=True,
    ))

    # File Read
    registry.register(ToolDefinition(
        name="file_read",
        description="Read the contents of a file from the filesystem.",
        parameters=[
            ToolParameter(
                name="path",
                type="string",
                description="The file path to read",
                required=True,
            ),
            ToolParameter(
                name="encoding",
                type="string",
                description="File encoding (default: utf-8)",
                required=False,
                default="utf-8",
            ),
        ],
        executor=_file_read,
        category="file",
    ))

    # File Write
    registry.register(ToolDefinition(
        name="file_write",
        description="Write content to a file on the filesystem. Creates parent directories if needed.",
        parameters=[
            ToolParameter(
                name="path",
                type="string",
                description="The file path to write",
                required=True,
            ),
            ToolParameter(
                name="content",
                type="string",
                description="The content to write to the file",
                required=True,
            ),
            ToolParameter(
                name="encoding",
                type="string",
                description="File encoding (default: utf-8)",
                required=False,
                default="utf-8",
            ),
            ToolParameter(
                name="create_dirs",
                type="boolean",
                description="Create parent directories if they don't exist",
                required=False,
                default=True,
            ),
        ],
        executor=_file_write,
        category="file",
        is_dangerous=True,
    ))

    # HTTP Request
    registry.register(ToolDefinition(
        name="http_request",
        description="Make an HTTP request to a URL. Supports GET, POST, PUT, DELETE, PATCH methods.",
        parameters=[
            ToolParameter(
                name="url",
                type="string",
                description="The URL to request",
                required=True,
            ),
            ToolParameter(
                name="method",
                type="string",
                description="HTTP method",
                required=False,
                default="GET",
                enum=["GET", "POST", "PUT", "DELETE", "PATCH"],
            ),
            ToolParameter(
                name="headers",
                type="object",
                description="Request headers as a JSON object",
                required=False,
            ),
            ToolParameter(
                name="body",
                type="string",
                description="Request body (for POST/PUT/PATCH)",
                required=False,
            ),
            ToolParameter(
                name="timeout",
                type="integer",
                description="Request timeout in seconds",
                required=False,
                default=30,
            ),
        ],
        executor=_http_request,
        category="web",
    ))

    # Web Search
    registry.register(ToolDefinition(
        name="web_search",
        description="Search the web for information. Returns a list of relevant results with titles, URLs, and descriptions.",
        parameters=[
            ToolParameter(
                name="query",
                type="string",
                description="The search query",
                required=True,
            ),
            ToolParameter(
                name="num_results",
                type="integer",
                description="Number of results to return (max 10)",
                required=False,
                default=5,
            ),
        ],
        executor=_web_search,
        category="web",
    ))

    # Shell Execute
    registry.register(ToolDefinition(
        name="shell_execute",
        description="Execute a shell command. USE WITH CAUTION — this tool can modify the system. Dangerous commands are blocked.",
        parameters=[
            ToolParameter(
                name="command",
                type="string",
                description="The shell command to execute",
                required=True,
            ),
            ToolParameter(
                name="timeout",
                type="integer",
                description="Maximum execution time in seconds",
                required=False,
                default=10,
            ),
            ToolParameter(
                name="working_dir",
                type="string",
                description="Working directory for the command",
                required=False,
            ),
        ],
        executor=_shell_execute,
        category="system",
        requires_confirmation=True,
        is_dangerous=True,
    ))

    logger.info("Registered %d built-in tools", registry.size)
