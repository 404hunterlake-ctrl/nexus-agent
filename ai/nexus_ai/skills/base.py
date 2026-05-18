"""Base Skill — Abstract base class for all skills.

Skills are multi-step capabilities that combine existing tools into
coherent workflows. Unlike tools (which are single operations), skills
orchestrate multiple tool calls, LLM interactions, and decision points
to accomplish complex tasks.
"""

from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from nexus_ai.llm.client import LLMClient
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.tools.registry import ToolRegistry, ToolResult


@dataclass
class SkillContext:
    """Execution context provided to a skill.

    Contains everything a skill needs to execute: the LLM client for
    reasoning, the tool registry for actions, and working memory for
    state management.

    Attributes:
        skill_id: Unique identifier for this skill execution.
        task_prompt: The user's original prompt.
        parameters: Skill-specific parameters.
        llm_client: The LLM client for generating text.
        tool_registry: The tool registry for executing tools.
        working_memory: Working memory for the current session.
        metadata: Additional metadata.
    """

    skill_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_prompt: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    llm_client: Optional[LLMClient] = None
    tool_registry: Optional[ToolRegistry] = None
    working_memory: Optional[WorkingMemory] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SkillResult:
    """Result of a skill execution.

    Attributes:
        success: Whether the skill completed successfully.
        output: The primary output of the skill.
        error: Error message if the skill failed.
        artifacts: Files or other artifacts produced.
        tool_calls_made: Number of tool calls made during execution.
        llm_calls_made: Number of LLM calls made during execution.
        duration_ms: Wall-clock execution time in milliseconds.
        intermediate_results: Results from intermediate steps.
    """

    success: bool
    output: str = ""
    error: Optional[str] = None
    artifacts: list[str] = field(default_factory=list)
    tool_calls_made: int = 0
    llm_calls_made: int = 0
    duration_ms: float = 0.0
    intermediate_results: list[dict[str, Any]] = field(default_factory=list)


class BaseSkill(ABC):
    """Abstract base class for all skills.

    Skills encapsulate multi-step workflows that combine tool calls,
    LLM reasoning, and decision-making. Subclasses must implement
    the `execute` method with their specific workflow logic.

    Attributes:
        name: Unique skill name.
        description: Human-readable description.
        required_tools: List of tool names this skill depends on.
        required_parameters: List of required parameter names.

    Usage:
        class MySkill(BaseSkill):
            name = "my_skill"
            description = "Does something complex"

            async def execute(self, context: SkillContext) -> SkillResult:
                # Step 1: Use LLM to plan
                # Step 2: Execute tools
                # Step 3: Combine results
                return SkillResult(success=True, output="Done")
    """

    name: str = "base_skill"
    description: str = "Base skill class"
    required_tools: list[str] = []
    required_parameters: list[str] = []

    @abstractmethod
    async def execute(self, context: SkillContext) -> SkillResult:
        """Execute the skill workflow.

        Args:
            context: The execution context with LLM client, tools, and memory.

        Returns:
            A SkillResult with the outcome.
        """
        ...

    def validate_context(self, context: SkillContext) -> list[str]:
        """Validate that the context has everything needed for execution.

        Args:
            context: The execution context to validate.

        Returns:
            List of validation error messages (empty if valid).
        """
        errors: list[str] = []

        if not context.task_prompt:
            errors.append("No task prompt provided")

        # Check required parameters
        for param in self.required_parameters:
            if param not in context.parameters:
                errors.append(f"Missing required parameter: {param}")

        # Check required tools
        if context.tool_registry:
            for tool_name in self.required_tools:
                if context.tool_registry.get(tool_name) is None:
                    errors.append(f"Required tool not available: {tool_name}")

        return errors

    async def safe_execute(self, context: SkillContext) -> SkillResult:
        """Execute with validation and timing.

        Args:
            context: The execution context.

        Returns:
            A SkillResult, including error info if validation or execution fails.
        """
        start_time = time.monotonic()

        # Validate
        errors = self.validate_context(context)
        if errors:
            return SkillResult(
                success=False,
                error=f"Validation failed: {'; '.join(errors)}",
                duration_ms=(time.monotonic() - start_time) * 1000,
            )

        # Execute
        try:
            result = await self.execute(context)
            result.duration_ms = (time.monotonic() - start_time) * 1000
            return result
        except Exception as exc:
            return SkillResult(
                success=False,
                error=f"Execution error: {exc}",
                duration_ms=(time.monotonic() - start_time) * 1000,
            )

    async def _call_llm(
        self,
        context: SkillContext,
        prompt: str,
        system: str = "",
    ) -> str:
        """Helper to call the LLM client.

        Args:
            context: The skill context with the LLM client.
            prompt: The user prompt.
            system: Optional system prompt.

        Returns:
            The LLM response content.
        """
        if context.llm_client is None:
            return ""

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = await context.llm_client.complete(messages)
        return response.content

    async def _call_tool(
        self,
        context: SkillContext,
        tool_name: str,
        args: dict[str, Any],
    ) -> ToolResult:
        """Helper to call a tool from the registry.

        Args:
            context: The skill context with the tool registry.
            tool_name: The tool to call.
            args: The tool arguments.

        Returns:
            The ToolResult.
        """
        if context.tool_registry is None:
            return ToolResult(success=False, error="No tool registry available")

        return await context.tool_registry.execute(tool_name, args)
