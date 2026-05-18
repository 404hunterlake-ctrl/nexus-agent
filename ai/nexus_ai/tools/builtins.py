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

import ast
import asyncio
import json
import logging
import math
import os
import resource
import shlex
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
    "rm -rf /*",
    "mkfs",
    "dd if=",
    ":(){ :|:& };:",
    "> /dev/sda",
    "chmod -R 777 /",
    "chown -R",
    "wget ",
    "curl ",
    "nc -",
    "/dev/tcp",
    "bash -i",
    "sh -i",
    "python -c",
    "perl -e",
    "ruby -e",
    "node -e",
    "exec ",
    "eval ",
    "mkfifo",
    "nohup",
    "crontab",
    "systemctl",
    "service ",
    "passwd",
    "shadow",
    "ssh ",
    "scp ",
    "rsync",
]

ALLOWED_COMMAND_PATHS = [
    "/usr/bin",
    "/bin",
    "/usr/local/bin",
]

# ---------------------------------------------------------------------------
# Safety: blocked imports / dangerous patterns for code_execute (AST-based)
# ---------------------------------------------------------------------------
BLOCKED_IMPORT_MODULES = {
    "subprocess", "os", "shutil", "ctypes", "importlib",
    "socket", "http", "urllib", "requests", "pickle",
    "shelve", "marshal", "code", "codeop", "compileall",
    "multiprocessing", "threading", "signal", "pty",
    "fcntl", "syslog", "resource",
}

BLOCKED_BUILTINS = {
    "eval", "exec", "compile", "__import__", "open",
    "input", "breakpoint", "globals", "locals",
    "vars", "dir", "getattr", "setattr", "delattr",
    "type", "object", "classmethod", "staticmethod",
}

BLOCKED_ATTR_PATTERNS = {
    ("os", "system"), ("os", "exec"), ("os", "spawn"),
    ("os", "popen"), ("os", "kill"), ("os", "remove"),
    ("os", "unlink"), ("shutil", "rmtree"),
    ("subprocess", "run"), ("subprocess", "call"),
    ("subprocess", "Popen"), ("subprocess", "check_output"),
    ("ctypes", "CDLL"), ("importlib", "import_module"),
}

# ---------------------------------------------------------------------------
# Safety: allowed directories for file operations
# ---------------------------------------------------------------------------
ALLOWED_READ_DIRS: list[str] = []
ALLOWED_WRITE_DIRS: list[str] = []

BLOCKED_READ_DIRS = [
    "/etc",
    "/root",
    "/home",
    "/var",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
    "/lib",
    "/usr/lib",
    "/snap",
    "/run",
]

BLOCKED_WRITE_DIRS = [
    "/etc",
    "/root",
    "/home",
    "/var",
    "/bin",
    "/sbin",
    "/usr",
    "/lib",
    "/boot",
    "/proc",
    "/sys",
    "/dev",
    "/snap",
    "/run",
    "/opt",
]


def _get_allowed_dirs(base_list: list[str], fallback_dirs: list[Path]) -> list[Path]:
    """Resolve allowed directories, using fallbacks if the base list is empty."""
    if base_list:
        return [Path(d).resolve() for d in base_list]
    return [d.resolve() for d in fallback_dirs if d.exists()]


def _get_project_allowed_dirs() -> list[Path]:
    """Return the default project-related directories for file access."""
    dirs: list[Path] = []
    # Current working directory
    dirs.append(Path.cwd())
    # Temp directories
    dirs.append(Path(tempfile.gettempdir()))
    # Project repo directory
    project_dir = Path("/home/z/my-project/repos")
    if project_dir.exists():
        dirs.append(project_dir)
    return dirs


def _check_path_allowed(resolved_path: Path, mode: str = "read") -> Optional[str]:
    """Verify a resolved path is within allowed directories.

    Args:
        resolved_path: The fully-resolved Path to check.
        mode: "read" or "write".

    Returns:
        None if allowed, or an error message string if denied.
    """
    if mode == "read":
        blocked = BLOCKED_READ_DIRS
        allowed_dirs = _get_allowed_dirs(ALLOWED_READ_DIRS, _get_project_allowed_dirs())
    else:
        blocked = BLOCKED_WRITE_DIRS
        allowed_dirs = _get_allowed_dirs(ALLOWED_WRITE_DIRS, _get_project_allowed_dirs())

    # Check if path falls under any blocked directory
    path_str = str(resolved_path)
    for blocked_dir in blocked:
        if path_str == blocked_dir or path_str.startswith(blocked_dir + "/"):
            # Allow if it's also under an explicitly allowed directory (e.g. project dir under /home)
            is_excepted = any(
                path_str == str(ad) or path_str.startswith(str(ad) + "/")
                for ad in allowed_dirs
            )
            if not is_excepted:
                return f"Error: Access denied — path is in a restricted directory: {blocked_dir}"

    # Check that path is within at least one allowed directory
    in_allowed = any(
        path_str == str(ad) or path_str.startswith(str(ad) + "/")
        for ad in allowed_dirs
    )
    if not in_allowed:
        return f"Error: Access denied — path is outside allowed directories"

    return None


# ---------------------------------------------------------------------------
# AST-based safe expression evaluator for calculator
# ---------------------------------------------------------------------------

_ALLOWED_AST_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Num,        # Python 3.7 compat
    ast.Constant,   # Python 3.8+
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Add,
    ast.Sub,
    ast.Invert,
    ast.Not,
    ast.BitAnd,
    ast.BitOr,
    ast.BitXor,
    ast.LShift,
    ast.RShift,
)

_ALLOWED_CALC_FUNCTIONS = {
    "abs", "round", "min", "max", "sum", "pow", "divmod",
    "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2",
    "sinh", "cosh", "tanh", "log", "log2", "log10", "exp",
    "ceil", "floor", "factorial", "gcd", "int", "float", "bool",
}

_ALLOWED_CALC_NAMES = {
    "pi", "e", "inf",
}

_SAFE_CALC_NAMESPACE: dict[str, Any] = {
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


class _SafeCalcVisitor(ast.NodeVisitor):
    """Walk an AST tree and reject any disallowed node types."""

    def __init__(self) -> None:
        self.errors: list[str] = []

    def generic_visit(self, node: ast.AST) -> None:
        # Allow only whitelisted node types
        if not isinstance(node, _ALLOWED_AST_NODES):
            self.errors.append(
                f"Disallowed AST node: {type(node).__name__}"
            )
            return  # Don't recurse into disallowed subtrees
        super().generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id not in _ALLOWED_CALC_NAMES and node.id not in _ALLOWED_CALC_FUNCTIONS:
            self.errors.append(f"Disallowed name: {node.id}")

    def visit_Call(self, node: ast.Call) -> None:
        # Only allow direct function calls by name (no attribute access like math.cos)
        if isinstance(node.func, ast.Name):
            if node.func.id not in _ALLOWED_CALC_FUNCTIONS:
                self.errors.append(f"Disallowed function call: {node.func.id}")
        else:
            self.errors.append("Only simple function calls by name are allowed")
            return
        # Recurse into arguments
        for arg in node.args:
            self.visit(arg)
        for kw in node.keywords:
            self.visit(kw.value)


def _safe_eval_ast(expression: str) -> Any:
    """Safely evaluate a math expression using AST parsing.

    Parses the expression, walks the AST to ensure only safe nodes,
    then compiles and evaluates in a restricted namespace.

    Args:
        expression: A mathematical expression string.

    Returns:
        The computed result.

    Raises:
        ValueError: If the expression contains disallowed constructs.
        SyntaxError: If the expression cannot be parsed.
    """
    tree = ast.parse(expression, mode="eval")

    visitor = _SafeCalcVisitor()
    visitor.visit(tree)

    if visitor.errors:
        raise ValueError(f"Invalid expression: {'; '.join(visitor.errors)}")

    code = compile(tree, "<calculator>", "eval")
    return eval(code, {"__builtins__": {}}, _SAFE_CALC_NAMESPACE)  # noqa: S307


# ---------------------------------------------------------------------------
# AST-based code analysis for code_execute sandbox
# ---------------------------------------------------------------------------

class _DangerousCodeVisitor(ast.NodeVisitor):
    """Walk an AST tree to detect dangerous imports, calls, and patterns."""

    def __init__(self) -> None:
        self.violations: list[str] = []

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root_module = alias.name.split(".")[0]
            if root_module in BLOCKED_IMPORT_MODULES:
                self.violations.append(f"Blocked import: {alias.name}")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            root_module = node.module.split(".")[0]
            if root_module in BLOCKED_IMPORT_MODULES:
                self.violations.append(f"Blocked import from: {node.module}")
            # Also check for specific dangerous attribute patterns
            for alias in node.names:
                full_name = f"{node.module}.{alias.name}"
                for mod, attr in BLOCKED_ATTR_PATTERNS:
                    if full_name == f"{mod}.{attr}" or full_name.startswith(f"{mod}.{attr}"):
                        self.violations.append(f"Blocked import: {full_name}")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        # Check for calls to blocked builtins like eval(), exec(), __import__()
        if isinstance(node.func, ast.Name):
            if node.func.id in BLOCKED_BUILTINS:
                self.violations.append(f"Blocked builtin call: {node.func.id}()")
        # Check for attribute access patterns like os.system()
        elif isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name):
                pair = (node.func.value.id, node.func.attr)
                if pair in BLOCKED_ATTR_PATTERNS:
                    self.violations.append(
                        f"Blocked dangerous call: {pair[0]}.{pair[1]}()"
                    )
                # Block any dunder attribute access
                if node.func.attr.startswith("__"):
                    self.violations.append(
                        f"Blocked dunder attribute access: {node.func.attr}"
                    )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        # Block __import__ and other dunder attributes
        if node.attr.startswith("__"):
            self.violations.append(f"Blocked dunder attribute access: {node.attr}")
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        # Block __import__ used as a name
        if node.id.startswith("__"):
            self.violations.append(f"Blocked dunder name: {node.id}")
        self.generic_visit(node)


def _analyze_code_safety(code: str) -> list[str]:
    """Parse code and detect dangerous patterns using AST analysis.

    Args:
        code: Python source code to analyze.

    Returns:
        A list of violation strings. Empty list means safe.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [f"Syntax error in code: {exc}"]

    visitor = _DangerousCodeVisitor()
    visitor.visit(tree)
    return visitor.violations


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def _calculator(expression: str) -> str:
    """Evaluate a mathematical expression safely.

    Supports basic arithmetic, trigonometry, logarithms, and constants.
    Uses AST-based safe evaluation to prevent code injection.

    Args:
        expression: A mathematical expression string (e.g., "2+2", "sin(pi/4)").

    Returns:
        The computed result as a string.
    """
    try:
        result = _safe_eval_ast(expression)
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
    Uses AST-based analysis to detect dangerous imports and calls.
    Currently supports Python execution.

    Args:
        code: The source code to execute.
        language: The programming language (currently only "python").
        timeout: Maximum execution time in seconds.

    Returns:
        The stdout output, or an error message.
    """
    if language.lower() != "python":
        return f"Error: Unsupported language: {language}. Only 'python' is supported."

    # AST-based safety analysis
    violations = _analyze_code_safety(code)
    if violations:
        return f"Error: Code safety check failed: {'; '.join(violations)}"

    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        try:
            # Set resource limits if available (Unix only)
            def _set_resource_limits() -> None:
                try:
                    # Limit CPU time to timeout seconds
                    resource.setrlimit(
                        resource.RLIMIT_CPU,
                        (timeout, timeout),
                    )
                    # Limit memory to 256MB
                    max_mem = 256 * 1024 * 1024
                    resource.setrlimit(
                        resource.RLIMIT_AS,
                        (max_mem, max_mem),
                    )
                    # No writing files from sandbox
                    resource.setrlimit(
                        resource.RLIMIT_NOFILE,
                        (0, 0),
                    )
                except (ValueError, OSError):
                    pass  # Resource limits not supported or failed

            # Build a prelude that sets resource limits inside the subprocess
            prelude = (
                "import resource as _res;\n"
                f"_res.setrlimit(_res.RLIMIT_CPU, ({timeout}, {timeout}));\n"
                f"_res.setrlimit(_res.RLIMIT_AS, (256*1024*1024, 256*1024*1024));\n"
                "del _res;\n"
            )

            with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as tmp2:
                tmp2.write(prelude + code)
                tmp2_path = tmp2.name

            try:
                result = subprocess.run(
                    ["python3", tmp2_path],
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
            finally:
                os.unlink(tmp2_path)

            output = result.stdout
            if result.stderr:
                # Filter out resource limit warnings from the prelude
                stderr_lines = result.stderr.strip().split("\n")
                filtered = [
                    line for line in stderr_lines
                    if "resource" not in line.lower() or "Error" in line or "Traceback" in line
                ]
                if filtered:
                    output += f"\n[STDERR]: {chr(10).join(filtered)}"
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

    Includes path traversal protection to ensure reads are only
    allowed from designated safe directories.

    Args:
        path: The file path to read.
        encoding: The file encoding (default: utf-8).

    Returns:
        The file contents, or an error message.
    """
    try:
        file_path = Path(path).resolve()

        # Path traversal protection
        access_error = _check_path_allowed(file_path, mode="read")
        if access_error:
            return access_error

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

    Includes path traversal protection to ensure writes are only
    allowed within designated safe directories.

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

        # Path traversal protection
        access_error = _check_path_allowed(file_path, mode="write")
        if access_error:
            return access_error

        if create_dirs:
            # Also check the parent directory is allowed
            parent_path = file_path.parent.resolve()
            parent_error = _check_path_allowed(parent_path, mode="write")
            if parent_error:
                return parent_error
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


def _validate_command_path(command_parts: list[str]) -> Optional[str]:
    """Validate that the command binary is in an allowed directory.

    Args:
        command_parts: Parsed command parts (first element is the binary).

    Returns:
        None if allowed, or an error message string if denied.
    """
    if not command_parts:
        return "Error: Empty command"

    binary = command_parts[0]

    # If it's an absolute path, check it directly
    if binary.startswith("/"):
        binary_path = Path(binary).resolve()
        if not binary_path.exists():
            return f"Error: Command not found: {binary}"
        if not any(str(binary_path).startswith(allowed + "/") or str(binary_path) == allowed
                   for allowed in ALLOWED_COMMAND_PATHS):
            return f"Error: Command path not in allowed directories: {binary}"
        return None

    # For relative command names, check each allowed directory
    for allowed_dir in ALLOWED_COMMAND_PATHS:
        candidate = Path(allowed_dir) / binary
        if candidate.exists():
            return None

    return f"Error: Command '{binary}' not found in allowed paths ({', '.join(ALLOWED_COMMAND_PATHS)})"


def _shell_execute(command: str, timeout: int = 10, working_dir: Optional[str] = None) -> str:
    """Execute a shell command with safety checks.

    This is a potentially dangerous tool. It performs safety checks including:
    - Blocking dangerous command patterns
    - Only allowing commands from whitelisted directories
    - Using shlex.split() instead of shell=True

    Should be used with caution and only in trusted contexts.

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

    # Parse command safely using shlex
    try:
        command_parts = shlex.split(command)
    except ValueError as exc:
        return f"Error: Invalid command syntax: {exc}"

    if not command_parts:
        return "Error: Empty command"

    # Validate command binary is in allowed paths
    path_error = _validate_command_path(command_parts)
    if path_error:
        return path_error

    try:
        result = subprocess.run(
            command_parts,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=working_dir,
            env={
                "PATH": ":".join(ALLOWED_COMMAND_PATHS),
                "HOME": os.environ.get("HOME", "/tmp"),
                "TMPDIR": tempfile.gettempdir(),
            },
        )
        output = result.stdout
        if result.stderr:
            output += f"\n[STDERR]: {result.stderr}"
        return output.strip() or "(no output)"
    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after {timeout}s"
    except FileNotFoundError:
        return f"Error: Command not found: {command_parts[0]}"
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
        description="Execute Python code in a sandboxed environment with AST-based safety checks. Returns stdout output.",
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
        description="Read the contents of a file from the filesystem. Path traversal protection limits reads to allowed directories.",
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
        description="Write content to a file on the filesystem. Creates parent directories if needed. Path traversal protection limits writes to allowed directories.",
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
        description="Execute a shell command. USE WITH CAUTION — this tool can modify the system. Dangerous commands are blocked. Only commands in /usr/bin, /bin, /usr/local/bin are allowed.",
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
