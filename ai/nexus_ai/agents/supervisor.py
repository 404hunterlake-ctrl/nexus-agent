"""Supervisor Agent — Delegates tasks to specialized sub-agents.

The SupervisorAgent receives tasks from the MainAgent, selects the
appropriate sub-agent, monitors execution, handles failures and
retries, and aggregates results.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import AgentType, AgentStatus, TaskResult, TaskStatus, TaskType  # noqa: E402

from nexus_ai.agents.base import BaseAgent
from nexus_ai.agents.coder import CoderAgent
from nexus_ai.agents.developer import DeveloperAgent
from nexus_ai.agents.cloud_ops import CloudOpsAgent
from nexus_ai.agents.tool_smith import ToolSmithAgent
from nexus_ai.agents.skill_smith import SkillSmithAgent
from nexus_ai.agents.data_analyst import DataAnalystAgent
from nexus_ai.agents.security_guard import SecurityGuardAgent
from nexus_ai.agents.sandbox import SandboxAgent
from nexus_ai.llm.client import LLMClient
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class SupervisorAgent(BaseAgent):
    """Agent that delegates tasks to specialized sub-agents.

    Maintains a pool of sub-agents, selects the appropriate one for
    each task, monitors execution, handles failures, and aggregates
    results from multiple sub-agents when needed.

    Attributes:
        agent_type: Always AgentType.SUPERVISOR.
    """

    agent_type = AgentType.SUPERVISOR
    system_prompt = """\
You are the NEXUS SupervisorAgent. Your role is to:
1. Receive tasks from the MainAgent
2. Select the most appropriate sub-agent for the task
3. Monitor sub-agent execution
4. Handle failures and retry with different approaches
5. Aggregate results when multiple sub-agents contribute

You manage the following sub-agents:
- CoderAgent: Code generation, debugging, code review
- DeveloperAgent: Full software development lifecycle
- CloudOpsAgent: Cloud infrastructure and operations
- ToolSmithAgent: Dynamic tool creation
- SkillSmithAgent: Dynamic skill creation
- DataAnalystAgent: Data analysis and visualization
- SecurityGuardAgent: Security analysis and auditing
- SandboxAgent: Safe code execution and testing

Always explain your delegation decisions and provide clear result summaries.
"""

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
        self._sub_agents: dict[AgentType, BaseAgent] = {}
        self._max_retries = 2
        self._init_sub_agents()

    def _init_sub_agents(self) -> None:
        """Initialize all sub-agent instances."""
        agent_classes = [
            (AgentType.CODER, CoderAgent),
            (AgentType.DEVELOPER, DeveloperAgent),
            (AgentType.CLOUD_OPS, CloudOpsAgent),
            (AgentType.TOOL_SMITH, ToolSmithAgent),
            (AgentType.SKILL_SMITH, SkillSmithAgent),
            (AgentType.DATA_ANALYST, DataAnalystAgent),
            (AgentType.SECURITY_GUARD, SecurityGuardAgent),
            (AgentType.SANDBOX, SandboxAgent),
        ]

        for agent_type, agent_class in agent_classes:
            agent = agent_class(
                llm_client=self._llm_client,
                tool_registry=self._tool_registry,
                working_memory=WorkingMemory(),  # Each agent gets its own working memory
                short_term_memory=self._short_term_memory,  # Shared short-term
                long_term_memory=self._long_term_memory,  # Shared long-term
            )
            self._sub_agents[agent_type] = agent

    def _select_sub_agent(self, task_type: str, context: Optional[dict[str, Any]] = None) -> Optional[BaseAgent]:
        """Select the best sub-agent for a task.

        Args:
            task_type: The classified task type.
            context: Optional context with recommended agent.

        Returns:
            The selected BaseAgent, or None if no suitable agent found.
        """
        # Check context for explicit recommendation
        if context and "recommended_agent" in context:
            rec = context["recommended_agent"]
            for agent_type, agent in self._sub_agents.items():
                if agent_type.value == rec:
                    return agent

        # Map task types to agent types
        task_agent_mapping: dict[str, AgentType] = {
            TaskType.CODE.value: AgentType.CODER,
            TaskType.RESEARCH.value: AgentType.CODER,  # Research often involves code
            TaskType.ANALYSIS.value: AgentType.DATA_ANALYST,
            TaskType.CREATIVE.value: AgentType.CODER,
            TaskType.SCRAPING.value: AgentType.CODER,
            TaskType.MONITORING.value: AgentType.CLOUD_OPS,
            TaskType.TOOL_CREATION.value: AgentType.TOOL_SMITH,
            TaskType.SKILL_CREATION.value: AgentType.SKILL_SMITH,
            TaskType.GENERAL.value: AgentType.CODER,
        }

        agent_type = task_agent_mapping.get(task_type, AgentType.CODER)
        return self._sub_agents.get(agent_type)

    async def run(self, prompt: str, context: Optional[dict[str, Any]] = None) -> TaskResult:
        """Execute a task by delegating to the appropriate sub-agent.

        Args:
            prompt: The task prompt.
            context: Optional context with task type and recommended agent.

        Returns:
            The task result from the sub-agent.
        """
        start_time = time.monotonic()
        task_type = (context or {}).get("task_type", TaskType.GENERAL.value)

        # Select the sub-agent
        sub_agent = self._select_sub_agent(task_type, context)
        if sub_agent is None:
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            return TaskResult(
                taskId="",
                status=TaskStatus.FAILED,
                output="",
                error=f"No suitable sub-agent found for task type: {task_type}",
                modelUsed="none",
                tokensUsed=0,
                durationMs=elapsed_ms,
            )

        logger.info(
            "Delegating task to %s (type: %s)",
            sub_agent.__class__.__name__,
            task_type,
        )

        # Execute with retry logic
        last_result: Optional[TaskResult] = None
        for attempt in range(self._max_retries + 1):
            result = await sub_agent.run(prompt, context)
            last_result = result

            if result.status == TaskStatus.SUCCESS:
                # Augment the result with supervisor metadata
                result.output = self._augment_result(result.output, sub_agent, attempt)
                return result

            if result.status == TaskStatus.PARTIAL:
                # Partial success — return what we have
                result.output = self._augment_result(result.output, sub_agent, attempt)
                return result

            # Failed — try a different approach
            logger.warning(
                "Sub-agent %s failed (attempt %d/%d): %s",
                sub_agent.__class__.__name__,
                attempt + 1,
                self._max_retries + 1,
                result.error,
            )

            if attempt < self._max_retries:
                # Try a different sub-agent on retry
                alternative = self._get_alternative_agent(task_type, sub_agent)
                if alternative:
                    sub_agent = alternative
                    logger.info("Retrying with %s", sub_agent.__class__.__name__)

        # All attempts failed
        return last_result or TaskResult(
            taskId="",
            status=TaskStatus.FAILED,
            output="",
            error="All sub-agent attempts failed",
            modelUsed="none",
            tokensUsed=0,
            durationMs=int((time.monotonic() - start_time) * 1000),
        )

    def _get_alternative_agent(self, task_type: str, failed_agent: BaseAgent) -> Optional[BaseAgent]:
        """Get an alternative sub-agent after a failure.

        Args:
            task_type: The task type.
            failed_agent: The agent that failed.

        Returns:
            An alternative BaseAgent, or None.
        """
        # Try the DeveloperAgent as a fallback for coding tasks
        if isinstance(failed_agent, CoderAgent):
            return self._sub_agents.get(AgentType.DEVELOPER)

        # Try the CoderAgent as a general fallback
        if not isinstance(failed_agent, CoderAgent):
            return self._sub_agents.get(AgentType.CODER)

        return None

    def _augment_result(self, output: str, sub_agent: BaseAgent, attempt: int) -> str:
        """Add supervisor metadata to the sub-agent's result.

        Args:
            output: The sub-agent's output.
            sub_agent: The sub-agent that produced the result.
            attempt: The attempt number (0-based).

        Returns:
            The augmented output string.
        """
        if attempt == 0:
            return output

        # Only add metadata on retries
        return (
            f"[Completed by {sub_agent.__class__.__name__} on attempt {attempt + 1}]\n\n"
            + output
        )

    def get_sub_agent_status(self) -> dict[str, Any]:
        """Get the status of all sub-agents.

        Returns:
            Dict mapping agent type to status info.
        """
        return {
            agent_type.value: {
                "status": agent.status.value,
                "agent_id": agent.agent_id,
            }
            for agent_type, agent in self._sub_agents.items()
        }
