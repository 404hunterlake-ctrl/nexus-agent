"""Coder Agent — Code generation, debugging, and review.

The CoderAgent specializes in all aspects of software code: writing new
code, fixing bugs, reviewing existing code, optimizing performance,
and generating tests.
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
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class CoderAgent(BaseAgent):
    """Agent specialized in code generation, debugging, and review.

    Capabilities:
        - Generate code in multiple programming languages
        - Fix bugs with error context analysis
        - Review code for quality, security, and performance
        - Generate unit and integration tests
        - Optimize code for performance and readability

    Attributes:
        agent_type: Always AgentType.CODER.
    """

    agent_type = AgentType.CODER
    system_prompt = """\
You are the NEXUS CoderAgent, an expert software engineer specializing in code generation, debugging, and review.

Your capabilities:
1. **Code Generation**: Write clean, well-documented, production-quality code in Python, JavaScript, TypeScript, Rust, Go, and more
2. **Bug Fixing**: Analyze error messages and stack traces, identify root causes, and implement fixes
3. **Code Review**: Evaluate code for correctness, security, performance, maintainability, and adherence to best practices
4. **Test Generation**: Write comprehensive unit tests, integration tests, and edge case coverage
5. **Refactoring**: Improve code structure, readability, and performance while preserving behavior

Guidelines:
- Always include proper error handling
- Follow language-specific conventions and best practices
- Write self-documenting code with appropriate comments
- Consider edge cases and error conditions
- Provide clear explanations of your approach
- When debugging, analyze the error message carefully before proposing fixes
- When reviewing, focus on: correctness, security, performance, readability, and testability

Use the available tools to read files, execute code, and verify your work.
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write", "shell_execute"]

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

    async def generate_code(
        self,
        prompt: str,
        language: str = "python",
        context: Optional[dict[str, Any]] = None,
    ) -> str:
        """Generate code from a natural language description.

        Args:
            prompt: Description of the code to generate.
            language: Target programming language.
            context: Optional additional context.

        Returns:
            The generated code string.
        """
        enhanced_prompt = (
            f"Generate {language} code for the following:\n\n{prompt}\n\n"
            f"Requirements:\n"
            f"- Language: {language}\n"
            f"- Include proper error handling\n"
            f"- Add docstrings and comments\n"
            f"- Follow {language} best practices\n"
            f"- Output ONLY the code, wrapped in a code block"
        )

        if context:
            enhanced_prompt += f"\n\nAdditional context:\n{context}"

        result = await self.run(enhanced_prompt)
        return result.output

    async def fix_bug(
        self,
        code: str,
        error_message: str,
        language: str = "python",
    ) -> str:
        """Fix a bug in the given code.

        Args:
            code: The buggy code.
            error_message: The error message or stack trace.
            language: The programming language.

        Returns:
            The fixed code string.
        """
        prompt = (
            f"Fix the bug in this {language} code.\n\n"
            f"**Code:**\n```\n{code}\n```\n\n"
            f"**Error:**\n```\n{error_message}\n```\n\n"
            "Analyze the error, identify the root cause, and provide the fixed code. "
            "Explain what was wrong and how you fixed it."
        )

        result = await self.run(prompt)
        return result.output

    async def review_code(
        self,
        code: str,
        language: str = "python",
        focus: str = "all",
    ) -> str:
        """Review code and provide feedback.

        Args:
            code: The code to review.
            language: The programming language.
            focus: Review focus area (all, security, performance, readability).

        Returns:
            The review feedback string.
        """
        focus_descriptions = {
            "all": "correctness, security, performance, readability, and maintainability",
            "security": "security vulnerabilities, input validation, and attack surface",
            "performance": "performance bottlenecks, algorithmic complexity, and optimization",
            "readability": "code clarity, naming, documentation, and structure",
        }

        focus_text = focus_descriptions.get(focus, focus_descriptions["all"])

        prompt = (
            f"Review this {language} code, focusing on {focus_text}.\n\n"
            f"**Code:**\n```\n{code}\n```\n\n"
            "Provide a structured review with:\n"
            "1. Overall assessment (1-5 rating)\n"
            "2. Issues found (categorized by severity: critical/warning/info)\n"
            "3. Specific improvement suggestions\n"
            "4. Refactored code if applicable"
        )

        result = await self.run(prompt)
        return result.output

    async def generate_tests(
        self,
        code: str,
        language: str = "python",
        test_framework: str = "pytest",
    ) -> str:
        """Generate tests for the given code.

        Args:
            code: The code to test.
            language: The programming language.
            test_framework: The testing framework to use.

        Returns:
            The generated test code string.
        """
        prompt = (
            f"Generate comprehensive tests for this {language} code using {test_framework}.\n\n"
            f"**Code:**\n```\n{code}\n```\n\n"
            "Requirements:\n"
            "- Test all public functions/methods\n"
            "- Cover normal cases, edge cases, and error conditions\n"
            "- Use appropriate assertions\n"
            f"- Follow {test_framework} conventions\n"
            "- Output ONLY the test code"
        )

        result = await self.run(prompt)
        return result.output
