"""Base Agent — ReAct (Observe → Think → Act → Reflect) loop.

All agents in NEXUS inherit from BaseAgent, which provides:
    - The ReAct reasoning loop
    - Tool usage via the tool registry
    - Memory integration (working + short-term + long-term)
    - Task decomposition
    - Error handling and self-correction
    - LLM interaction with prompt management
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import AgentType, AgentStatus, TaskResult, TaskStatus  # noqa: E402

from nexus_ai.config import get_config
from nexus_ai.llm.client import LLMClient, LLMResponse
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry, ToolResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Action types for the ReAct loop
# ---------------------------------------------------------------------------

class ActionType(str):
    """Constants for ReAct action types."""

    THINK = "think"
    ACT = "act"
    OBSERVE = "observe"
    REFLECT = "reflect"
    RESPOND = "respond"
    DELEGATE = "delegate"


@dataclass
class AgentAction:
    """A single action in the ReAct loop.

    Attributes:
        action_type: The type of action (think, act, observe, etc.).
        content: The content of the action.
        tool_name: Name of the tool to call (for ACT actions).
        tool_args: Arguments for the tool call.
        metadata: Additional metadata.
    """

    action_type: str
    content: str = ""
    tool_name: Optional[str] = None
    tool_args: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentObservation:
    """An observation from the environment or tool execution.

    Attributes:
        content: The observation content.
        source: Where the observation came from (tool name, user, etc.).
        success: Whether the observation indicates success.
        metadata: Additional metadata.
    """

    content: str
    source: str = ""
    success: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ReActStep:
    """A complete step in the ReAct loop.

    Attributes:
        step_number: The step index (0-based).
        thought: The agent's reasoning for this step.
        action: The action the agent decided to take.
        observation: The result of the action.
        timestamp: Unix timestamp.
    """

    step_number: int
    thought: str = ""
    action: Optional[AgentAction] = None
    observation: Optional[AgentObservation] = None
    timestamp: float = field(default_factory=time.time)


class BaseAgent(ABC):
    """Base agent with ReAct (Observe → Think → Act → Reflect) loop.

    All NEXUS agents inherit from this class. It provides the core
    reasoning loop, tool integration, memory management, and LLM
    interaction. Subclasses customize behavior through system prompts,
    tool selection, and action interpretation.

    The ReAct loop operates in cycles:
        1. Observe: Process the current input/observation
        2. Think: Reason about what to do next
        3. Act: Execute a tool or generate output
        4. Reflect: Evaluate the result and plan next steps

    Attributes:
        agent_type: The type of agent (for protocol messages).
        agent_id: Unique agent identifier.
        system_prompt: The system prompt that defines the agent's behavior.
        available_tools: List of tool names this agent can use.

    Usage:
        class MyAgent(BaseAgent):
            agent_type = AgentType.CODER
            system_prompt = "You are a coding assistant."

        agent = MyAgent(llm_client=client, tool_registry=registry)
        result = await agent.run("Write a Python function to sort a list")
    """

    agent_type: AgentType = AgentType.MAIN
    system_prompt: str = "You are a helpful AI assistant."
    available_tools: list[str] = []

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        tool_registry: Optional[ToolRegistry] = None,
        working_memory: Optional[WorkingMemory] = None,
        short_term_memory: Optional[ShortTermMemory] = None,
        long_term_memory: Optional[LongTermMemory] = None,
        agent_id: Optional[str] = None,
    ) -> None:
        self._llm_client = llm_client
        self._tool_registry = tool_registry or ToolRegistry()
        self._working_memory = working_memory or WorkingMemory()
        self._short_term_memory = short_term_memory or ShortTermMemory()
        self._long_term_memory = long_term_memory or LongTermMemory()
        self._agent_id = agent_id or str(uuid.uuid4())
        self._status = AgentStatus.IDLE
        self._current_task_id: Optional[str] = None
        self._react_history: list[ReActStep] = []
        self._config = get_config().agent

    @property
    def agent_id(self) -> str:
        """The unique agent identifier."""
        return self._agent_id

    @property
    def status(self) -> AgentStatus:
        """The current agent status."""
        return self._status

    @property
    def llm_client(self) -> LLMClient:
        """The LLM client, raising if not set."""
        if self._llm_client is None:
            raise RuntimeError("LLM client not configured for this agent")
        return self._llm_client

    @property
    def tool_registry(self) -> ToolRegistry:
        """The tool registry."""
        return self._tool_registry

    @property
    def working_memory(self) -> WorkingMemory:
        """The working memory store."""
        return self._working_memory

    @property
    def short_term_memory(self) -> ShortTermMemory:
        """The short-term memory store."""
        return self._short_term_memory

    @property
    def long_term_memory(self) -> LongTermMemory:
        """The long-term memory store."""
        return self._long_term_memory

    async def run(self, prompt: str, context: Optional[dict[str, Any]] = None) -> TaskResult:
        """Execute the agent's ReAct loop for a given prompt.

        This is the main entry point for agent execution. It runs the
        Observe → Think → Act → Reflect cycle until the task is complete
        or the maximum iteration count is reached.

        Args:
            prompt: The user's task prompt.
            context: Optional additional context.

        Returns:
            A TaskResult with the outcome.
        """
        self._status = AgentStatus.WORKING
        self._react_history.clear()
        start_time = time.monotonic()

        # Store the initial task in working memory
        self._working_memory.store(
            "task_prompt",
            {"role": "user", "content": prompt},
            entry_type="message",
        )

        # Initialize conversation with system prompt and user prompt
        messages = self._build_initial_messages(prompt, context)

        try:
            result = await self._react_loop(messages, prompt)
            self._status = AgentStatus.IDLE
            return result
        except Exception as exc:
            self._status = AgentStatus.FAILED
            logger.error("Agent %s failed: %s", self._agent_id, exc)
            return TaskResult(
                taskId=self._current_task_id or "",
                status=TaskStatus.FAILED,
                output="",
                error=str(exc),
                modelUsed=self._llm_client.model if self._llm_client else "unknown",
                tokensUsed=0,
                durationMs=int((time.monotonic() - start_time) * 1000),
            )

    async def _react_loop(
        self,
        messages: list[dict[str, str]],
        original_prompt: str,
    ) -> TaskResult:
        """Execute the ReAct reasoning loop.

        Args:
            messages: The initial conversation messages.
            original_prompt: The user's original prompt.

        Returns:
            The final TaskResult.
        """
        start_time = time.monotonic()
        total_tokens = 0
        artifacts: list[str] = []

        for step_num in range(self._config.max_react_iterations):
            step = ReActStep(step_number=step_num)

            # === THINK ===
            thought = await self._think(messages)
            step.thought = thought

            # Determine the next action from the thought
            action = self._parse_action(thought)
            step.action = action

            # === ACT ===
            if action.action_type == ActionType.RESPOND:
                # Final answer — we're done
                observation = AgentObservation(
                    content=action.content,
                    source="agent",
                    success=True,
                )
                step.observation = observation
                self._react_history.append(step)

                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                return TaskResult(
                    taskId=self._current_task_id or "",
                    status=TaskStatus.SUCCESS,
                    output=action.content,
                    modelUsed=self._llm_client.model if self._llm_client else "unknown",
                    tokensUsed=total_tokens,
                    durationMs=elapsed_ms,
                    artifacts=artifacts,
                )

            elif action.action_type == ActionType.ACT and action.tool_name:
                # Execute a tool
                tool_result = await self._execute_tool(action.tool_name, action.tool_args)
                observation_content = str(tool_result.output) if tool_result.success else f"Error: {tool_result.error}"
                observation = AgentObservation(
                    content=observation_content,
                    source=action.tool_name,
                    success=tool_result.success,
                )

                # Track artifacts from tool results
                if tool_result.artifacts:
                    artifacts.extend(tool_result.artifacts)

                # Add tool result to messages
                messages.append({
                    "role": "assistant",
                    "content": f"I'll use the {action.tool_name} tool.",
                })
                messages.append({
                    "role": "user",
                    "content": f"Tool result: {observation_content[:2000]}",
                })

            elif action.action_type == ActionType.DELEGATE:
                # Delegate to another agent (subclasses override this)
                observation = AgentObservation(
                    content="Delegation not supported by this agent type",
                    source="system",
                    success=False,
                )
                messages.append({
                    "role": "user",
                    "content": f"Delegation result: {observation.content}",
                })

            else:
                # Pure thinking step — continue
                observation = AgentObservation(
                    content=thought,
                    source="thinking",
                    success=True,
                )
                messages.append({
                    "role": "assistant",
                    "content": thought,
                })

            step.observation = observation
            self._react_history.append(step)

            # Store in working memory
            self._working_memory.store(
                f"step_{step_num}",
                {
                    "thought": thought[:500],
                    "action": action.action_type,
                    "observation": observation.content[:500],
                },
                entry_type="react_step",
            )

            # === REFLECT ===
            if self._config.reflection_enabled and step_num > 0 and step_num % 3 == 0:
                await self._reflect(messages, step_num)

        # Max iterations reached
        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        final_thought = self._react_history[-1].thought if self._react_history else "Max iterations reached"
        return TaskResult(
            taskId=self._current_task_id or "",
            status=TaskStatus.PARTIAL,
            output=final_thought,
            error="Maximum ReAct iterations reached without a final answer",
            modelUsed=self._llm_client.model if self._llm_client else "unknown",
            tokensUsed=total_tokens,
            durationMs=elapsed_ms,
            artifacts=artifacts,
        )

    async def _think(self, messages: list[dict[str, str]]) -> str:
        """Generate the agent's next thought using the LLM.

        Args:
            messages: The conversation history.

        Returns:
            The agent's thought/response text.
        """
        if self._llm_client is None:
            return "I need to think about this, but no LLM client is available."

        # Add tool descriptions to the prompt if tools are available
        tools_prompt = self._build_tools_prompt()
        system_with_tools = self.system_prompt
        if tools_prompt:
            system_with_tools += "\n\n" + tools_prompt

        # Build the full message list
        full_messages = [{"role": "system", "content": system_with_tools}] + messages

        # Add relevant long-term memory facts
        relevant_facts = self._long_term_memory.retrieve_relevant(
            messages[-1].get("content", "") if messages else "",
            limit=3,
        )
        if relevant_facts:
            facts_text = "\n".join(f"- {f.content}" for f in relevant_facts)
            full_messages.insert(1, {
                "role": "system",
                "content": f"Relevant knowledge:\n{facts_text}",
            })

        response = await self._llm_client.complete(full_messages)
        return response.content

    async def _reflect(self, messages: list[dict[str, str]], step_num: int) -> None:
        """Reflect on progress and adjust strategy.

        Args:
            messages: The conversation history.
            step_num: The current step number.
        """
        if self._llm_client is None:
            return

        # Build a reflection prompt
        recent_steps = self._react_history[-3:]
        steps_summary = "\n".join(
            f"Step {s.step_number}: {s.thought[:200]}"
            for s in recent_steps
        )

        reflection_prompt = (
            f"You are at step {step_num} of your task. Reflect on your progress:\n"
            f"{steps_summary}\n\n"
            "Are you making progress? Should you change your approach? "
            "Provide a brief reflection (1-2 sentences)."
        )

        reflection_messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": reflection_prompt},
        ]

        response = await self._llm_client.complete(reflection_messages, max_tokens=150)
        messages.append({
            "role": "user",
            "content": f"[Self-reflection]: {response.content}",
        })

        self._working_memory.store(
            f"reflection_{step_num}",
            response.content,
            entry_type="reflection",
        )

    async def _execute_tool(self, tool_name: str, tool_args: dict[str, Any]) -> ToolResult:
        """Execute a tool with error handling.

        Args:
            tool_name: The tool to execute.
            tool_args: The tool arguments.

        Returns:
            The ToolResult.
        """
        if self._tool_registry is None:
            return ToolResult(success=False, error="No tool registry available")

        tool = self._tool_registry.get(tool_name)
        if tool is None:
            return ToolResult(success=False, error=f"Tool not found: {tool_name}")

        if tool.requires_confirmation:
            logger.warning("Tool '%s' requires confirmation — auto-approving for now", tool_name)

        try:
            result = await self._tool_registry.execute(tool_name, tool_args)
            logger.info(
                "Tool '%s' executed: success=%s, time=%.1fms",
                tool_name,
                result.success,
                result.execution_time_ms,
            )
            return result
        except Exception as exc:
            logger.error("Tool '%s' execution failed: %s", tool_name, exc)
            return ToolResult(success=False, error=str(exc))

    def _parse_action(self, thought: str) -> AgentAction:
        """Parse the LLM's thought into a structured action.

        Looks for action indicators in the thought text:
            - "I'll use the [tool] tool" → ACT action
            - "The answer is:" → RESPOND action
            - "Let me delegate..." → DELEGATE action
            - Otherwise → THINK action (continue reasoning)

        Args:
            thought: The LLM's thought/response text.

        Returns:
            An AgentAction representing the parsed intent.
        """
        thought_lower = thought.lower()

        # Check for tool usage
        for tool_name in self._get_available_tool_names():
            # Match patterns like "use the calculator tool" or "using calculator"
            patterns = [
                f"use the {tool_name} tool",
                f"using the {tool_name} tool",
                f"using {tool_name}",
                f"call {tool_name}",
                f"let me {tool_name}",
                f"i'll {tool_name}",
            ]
            for pattern in patterns:
                if pattern in thought_lower:
                    # Try to extract arguments from the thought
                    tool_args = self._extract_tool_args(thought, tool_name)
                    return AgentAction(
                        action_type=ActionType.ACT,
                        content=thought,
                        tool_name=tool_name,
                        tool_args=tool_args,
                    )

        # Check for final answer
        answer_indicators = [
            "the answer is:",
            "final answer:",
            "here's the answer:",
            "the result is:",
            "here is the result:",
            "in conclusion,",
            "to summarize,",
        ]
        for indicator in answer_indicators:
            if indicator in thought_lower:
                return AgentAction(
                    action_type=ActionType.RESPOND,
                    content=thought,
                )

        # Check for delegation
        delegation_indicators = [
            "delegate this to",
            "let me delegate",
            "hand this off to",
            "assign this to",
        ]
        for indicator in delegation_indicators:
            if indicator in thought_lower:
                return AgentAction(
                    action_type=ActionType.DELEGATE,
                    content=thought,
                )

        # Default: continue thinking
        return AgentAction(
            action_type=ActionType.THINK,
            content=thought,
        )

    def _extract_tool_args(self, thought: str, tool_name: str) -> dict[str, Any]:
        """Try to extract tool arguments from the agent's thought.

        Uses a simple heuristic: looks for quoted strings, numbers,
        or key=value patterns near the tool name reference.

        Args:
            thought: The agent's thought text.
            tool_name: The tool being referenced.

        Returns:
            A dict of extracted arguments (may be empty).
        """
        # Try to find JSON-like arguments
        import re
        json_match = re.search(r'\{[^}]+\}', thought)
        if json_match:
            try:
                args = json.loads(json_match.group())
                if isinstance(args, dict):
                    return args
            except json.JSONDecodeError:
                pass

        # Try to extract quoted string arguments
        quoted = re.findall(r'"([^"]*)"', thought)
        if quoted:
            # Use the last quoted string as the first positional argument
            tool = self._tool_registry.get(tool_name)
            if tool and tool.parameters:
                first_param = tool.parameters[0]
                return {first_param.name: quoted[-1]}

        return {}

    def _build_initial_messages(
        self,
        prompt: str,
        context: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, str]]:
        """Build the initial conversation messages.

        Args:
            prompt: The user's prompt.
            context: Optional additional context.

        Returns:
            List of message dicts.
        """
        messages: list[dict[str, str]] = []

        # Add context if provided
        if context:
            context_str = json.dumps(context, indent=2, default=str)
            messages.append({
                "role": "system",
                "content": f"Additional context:\n{context_str[:2000]}",
            })

        # Add recent short-term memory summaries
        recent_summaries = self._short_term_memory.get_recent(3)
        if recent_summaries:
            summaries_text = "\n".join(f"- {s.content}" for s in recent_summaries)
            messages.append({
                "role": "system",
                "content": f"Previous conversation summaries:\n{summaries_text}",
            })

        # Add the user's prompt
        messages.append({"role": "user", "content": prompt})

        return messages

    def _build_tools_prompt(self) -> str:
        """Build a prompt section describing available tools.

        Returns:
            A string describing the tools, or empty if none available.
        """
        tool_names = self._get_available_tool_names()
        if not tool_names:
            return ""

        lines = ["You have access to the following tools:"]
        for name in tool_names:
            tool = self._tool_registry.get(name)
            if tool:
                params_desc = ", ".join(
                    f"{p.name}: {p.type}" for p in tool.parameters
                )
                lines.append(
                    f"- {name}: {tool.description} "
                    f"(parameters: {params_desc or 'none'})"
                )
        lines.append(
            "\nTo use a tool, say 'I'll use the [tool_name] tool' "
            "and include the arguments in JSON format."
        )
        return "\n".join(lines)

    def _get_available_tool_names(self) -> list[str]:
        """Get the list of tool names available to this agent.

        If available_tools is specified, returns only those.
        Otherwise, returns all tools from the registry.

        Returns:
            List of tool name strings.
        """
        if self.available_tools:
            return [name for name in self.available_tools if self._tool_registry.get(name)]
        return [t.name for t in self._tool_registry.list_tools()]

    def get_info(self) -> dict[str, Any]:
        """Return agent information in the protocol format."""
        import psutil

        try:
            mem_mb = psutil.Process().memory_info().rss / 1024 / 1024
        except ImportError:
            mem_mb = 0.0

        return {
            "agentId": self._agent_id,
            "agentType": self.agent_type.value,
            "status": self._status.value,
            "currentTask": self._current_task_id,
            "capabilities": self._get_available_tool_names(),
            "trustScore": 50,
            "memoryUsageMb": round(mem_mb, 1),
        }
