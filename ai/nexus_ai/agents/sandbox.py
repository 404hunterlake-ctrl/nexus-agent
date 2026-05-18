"""Sandbox Agent — Safe code execution and testing.

The SandboxAgent provides a controlled environment for executing
untrusted code, running tests, and validating outputs. It enforces
resource limits, timeouts, and safety constraints.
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
from nexus_ai.config import get_config
from nexus_ai.llm.client import LLMClient
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class SandboxAgent(BaseAgent):
    """Agent for safe code execution and testing in a sandboxed environment.

    Capabilities:
        - Execute Python code safely with resource limits
        - Run test suites and report results
        - Validate code output against expected results
        - Benchmark code performance
        - Test API endpoints
        - Run code linting and static analysis

    Attributes:
        agent_type: Always AgentType.SANDBOX.
    """

    agent_type = AgentType.SANDBOX
    system_prompt = """\
You are the NEXUS SandboxAgent, responsible for safe code execution and testing.

Your responsibilities:
1. **Safe Execution**: Run code in a sandboxed environment with resource limits
2. **Testing**: Execute test suites and report pass/fail results
3. **Validation**: Verify code output matches expected results
4. **Benchmarking**: Measure code performance (execution time, memory usage)
5. **Linting**: Run static analysis tools to check code quality
6. **API Testing**: Test HTTP endpoints and validate responses

Safety guidelines:
- Never execute code that could harm the system
- Always enforce timeouts on code execution
- Limit memory usage for executed code
- Block dangerous operations (file system modification outside sandbox, network access)
- Report all execution results including errors
- Clean up resources after execution

When testing, provide clear pass/fail results with explanations for any failures.
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write", "shell_execute"]

    async def execute_code(
        self,
        code: str,
        language: str = "python",
        timeout: int = 30,
        test_cases: Optional[list[dict[str, Any]]] = None,
    ) -> str:
        """Execute code in the sandbox and optionally test it.

        Args:
            code: The code to execute.
            language: The programming language.
            timeout: Execution timeout in seconds.
            test_cases: Optional test cases to run against the code.

        Returns:
            Execution and test results.
        """
        # First, execute the code
        execution_result = await self._tool_registry.execute(
            "code_execute",
            {"code": code, "language": language, "timeout": timeout},
        )

        results_parts = []
        results_parts.append("=== Code Execution ===")
        if execution_result.success:
            results_parts.append(f"Output:\n{execution_result.output}")
        else:
            results_parts.append(f"Error:\n{execution_result.error}")
            return "\n".join(results_parts)

        # Run test cases if provided
        if test_cases:
            results_parts.append("\n=== Test Cases ===")
            for i, test in enumerate(test_cases, 1):
                test_result = await self._run_test_case(code, test, i, language, timeout)
                results_parts.append(test_result)

        return "\n".join(results_parts)

    async def _run_test_case(
        self,
        code: str,
        test_case: dict[str, Any],
        test_num: int,
        language: str,
        timeout: int,
    ) -> str:
        """Run a single test case against code.

        Args:
            code: The original code.
            test_case: Dict with 'input' and 'expected' keys.
            test_num: Test case number.
            language: The programming language.
            timeout: Execution timeout.

        Returns:
            Test result string.
        """
        test_input = test_case.get("input", "")
        expected = test_case.get("expected", "")
        test_name = test_case.get("name", f"Test {test_num}")

        # Construct test code that runs the original code with the test input
        test_code = (
            f"{code}\n\n"
            f"# Test case: {test_name}\n"
            f"test_input = {repr(test_input)}\n"
            f"expected = {repr(expected)}\n"
            f"try:\n"
            f"    result = main(test_input) if 'main' in dir() else eval(str(test_input))\n"
            f"    if result == expected:\n"
            f"        print(f'PASS: {test_name}')\n"
            f"    else:\n"
            f"        print(f'FAIL: {test_name} - Expected {expected}, got {{result}}')\n"
            f"except Exception as e:\n"
            f"    print(f'ERROR: {test_name} - {{e}}')\n"
        )

        result = await self._tool_registry.execute(
            "code_execute",
            {"code": test_code, "language": language, "timeout": timeout},
        )

        if result.success:
            return f"Test {test_num} ({test_name}):\n{result.output}"
        else:
            return f"Test {test_num} ({test_name}): FAILED - {result.error}"

    async def run_lint(self, code: str, language: str = "python") -> str:
        """Run linting/static analysis on code.

        Args:
            code: The code to lint.
            language: The programming language.

        Returns:
            Linting results.
        """
        if language.lower() != "python":
            return f"Linting not supported for {language}"

        # Write code to temp file and run pylint/ruff
        lint_code = f"""
import ast
import sys

code = {repr(code)}

try:
    tree = ast.parse(code)
    issues = []

    # Check for common issues
    for node in ast.walk(tree):
        # Bare except
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(f"Line {{node.lineno}}: Bare except clause — catch specific exceptions instead")
        # Mutable default arguments
        if isinstance(node, ast.FunctionDef):
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(f"Line {{node.lineno}}: Mutable default argument in function '{{node.name}}'")
        # Global statement usage
        if isinstance(node, ast.Global):
            issues.append(f"Line {{node.lineno}}: Use of 'global' statement — consider refactoring")

    # Parse errors
    if issues:
        for issue in issues:
            print(issue)
    else:
        print("No linting issues found")
except SyntaxError as e:
    print(f"Syntax error at line {{e.lineno}}: {{e.msg}}")
"""
        result = await self._tool_registry.execute(
            "code_execute",
            {"code": lint_code, "language": "python", "timeout": 10},
        )

        return result.output if result.success else f"Lint error: {result.error}"

    async def benchmark(
        self,
        code: str,
        iterations: int = 100,
        language: str = "python",
    ) -> str:
        """Benchmark code execution time.

        Args:
            code: The code to benchmark.
            iterations: Number of iterations to run.
            language: The programming language.

        Returns:
            Benchmark results.
        """
        benchmark_code = f"""
import time

code = {repr(code)}

# Warm up
exec(code)

# Benchmark
times = []
for _ in range({iterations}):
    start = time.perf_counter()
    exec(code)
    end = time.perf_counter()
    times.append((end - start) * 1000)

avg_time = sum(times) / len(times)
min_time = min(times)
max_time = max(times)
p95_time = sorted(times)[int(len(times) * 0.95)]

print(f"Benchmark results ({{iterations}} iterations):")
print(f"  Average: {{avg_time:.3f}} ms")
print(f"  Min:     {{min_time:.3f}} ms")
print(f"  Max:     {{max_time:.3f}} ms")
print(f"  P95:     {{p95_time:.3f}} ms")
"""
        result = await self._tool_registry.execute(
            "code_execute",
            {"code": benchmark_code, "language": language, "timeout": 60},
        )

        return result.output if result.success else f"Benchmark error: {result.error}"
