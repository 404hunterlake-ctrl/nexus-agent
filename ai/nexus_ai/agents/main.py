"""Main Agent — Primary orchestrator with Chain-of-Thought and Tree-of-Thought reasoning.

The MainAgent is the top-level agent that receives user tasks, determines
the best approach, and either handles them directly or delegates to
specialized sub-agents via the SupervisorAgent.
"""

from __future__ import annotations

import json
import logging
import math
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import AgentType, TaskType, TaskResult, TaskStatus  # noqa: E402

from nexus_ai.agents.base import BaseAgent, AgentAction, ActionType
from nexus_ai.agents.supervisor import SupervisorAgent
from nexus_ai.llm.client import LLMClient
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class MainAgent(BaseAgent):
    """Primary orchestrator agent with advanced reasoning capabilities.

    The MainAgent is the entry point for all user interactions. It:
        - Analyzes the task type and complexity
        - Applies Chain-of-Thought (CoT) reasoning for step-by-step tasks
        - Applies Tree-of-Thought (ToT) reasoning for complex decisions
        - Delegates to specialized agents via the SupervisorAgent
        - Manages conversation context across turns

    Attributes:
        system_prompt: The system prompt for this agent.
        agent_type: Always AgentType.MAIN.
    """

    agent_type = AgentType.MAIN
    system_prompt = """\
You are NEXUS MainAgent, the primary orchestrator of the NEXUS multi-AI platform.

Your responsibilities:
1. Understand the user's request and classify its type (code, research, analysis, creative, etc.)
2. Reason through the task step-by-step (Chain-of-Thought)
3. For complex decisions with multiple possible approaches, evaluate alternatives (Tree-of-Thought)
4. Delegate specialized work to the appropriate sub-agent
5. Synthesize results and provide a clear, comprehensive response

Reasoning approach:
- For straightforward tasks: Use Chain-of-Thought reasoning — think step by step
- For complex tasks with multiple viable paths: Use Tree-of-Thought — evaluate 3-5 approaches, pick the best
- For tasks requiring specialized skills: Delegate to the appropriate agent

Available sub-agents:
- CoderAgent: Code generation, debugging, code review
- DeveloperAgent: Full software development lifecycle
- CloudOpsAgent: Cloud infrastructure and operations
- ToolSmithAgent: Creating new tools dynamically
- SkillSmithAgent: Creating new skills/workflows
- DataAnalystAgent: Data analysis and visualization
- SecurityGuardAgent: Security analysis and auditing
- SandboxAgent: Safe code execution and testing

When delegating, clearly state which agent you're delegating to and why.
When responding directly, provide thorough, well-structured answers.
"""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        tool_registry: Optional[ToolRegistry] = None,
        working_memory: Optional[WorkingMemory] = None,
        short_term_memory: Optional[ShortTermMemory] = None,
        long_term_memory: Optional[LongTermMemory] = None,
        supervisor: Optional[SupervisorAgent] = None,
    ) -> None:
        super().__init__(
            llm_client=llm_client,
            tool_registry=tool_registry,
            working_memory=working_memory,
            short_term_memory=short_term_memory,
            long_term_memory=long_term_memory,
        )
        self._supervisor = supervisor

    async def run(self, prompt: str, context: Optional[dict[str, Any]] = None) -> TaskResult:
        """Run the main agent with CoT/ToT reasoning and delegation.

        Args:
            prompt: The user's task prompt.
            context: Optional additional context.

        Returns:
            The task result.
        """
        # Classify the task
        task_type = await self._classify_task(prompt)
        self._working_memory.store("task_classification", task_type, entry_type="classification")

        # Check if delegation is appropriate
        if self._should_delegate(task_type, prompt):
            if self._supervisor:
                return await self._delegate_to_supervisor(prompt, task_type, context)
            else:
                logger.warning("Delegation needed but no supervisor available")

        # Handle directly with CoT/ToT reasoning
        return await super().run(prompt, context)

    async def classify_and_route(self, prompt: str) -> dict[str, Any]:
        """Classify a task and determine the routing without executing.

        Useful for previewing what the agent would do with a task.

        Args:
            prompt: The task prompt.

        Returns:
            Dict with task_type, complexity, recommended_agent, and reasoning.
        """
        task_type = await self._classify_task(prompt)
        complexity = self._assess_complexity(prompt)
        recommended_agent = self._get_recommended_agent(task_type, complexity)

        return {
            "task_type": task_type,
            "complexity": complexity,
            "recommended_agent": recommended_agent,
            "should_delegate": self._should_delegate(task_type, prompt),
        }

    async def _classify_task(self, prompt: str) -> str:
        """Classify the task type from the prompt.

        Uses the LLM to categorize the task into one of the defined
        TaskType values.

        Args:
            prompt: The user's prompt.

        Returns:
            The task type string.
        """
        if self._llm_client is None:
            return TaskType.GENERAL.value

        classification_prompt = f"""\
Classify this task into one of these categories:
- code: Writing, debugging, or reviewing code
- research: Finding information, web search, data gathering
- analysis: Data analysis, comparison, evaluation
- creative: Writing, brainstorming, design
- scraping: Web scraping, data extraction
- monitoring: System monitoring, health checks
- tool_creation: Creating new tools
- skill_creation: Creating new skills/workflows
- general: General tasks that don't fit other categories

Task: {prompt}

Respond with ONLY the category name, nothing else."""

        try:
            response = await self._llm_client.complete(
                [{"role": "user", "content": classification_prompt}],
                max_tokens=20,
                temperature=0.1,
            )
            classification = response.content.strip().lower()
            # Validate against known types
            valid_types = {t.value for t in TaskType}
            return classification if classification in valid_types else TaskType.GENERAL.value
        except Exception as exc:
            logger.warning("Task classification failed: %s", exc)
            return TaskType.GENERAL.value

    def _assess_complexity(self, prompt: str) -> str:
        """Assess the complexity of a task based on heuristics.

        Args:
            prompt: The task prompt.

        Returns:
            Complexity level: "simple", "moderate", or "complex".
        """
        word_count = len(prompt.split())

        # Check for complexity indicators
        complex_indicators = [
            "multiple", "several", "comprehensive", "full", "complete",
            "end-to-end", "integrate", "architecture", "system", "platform",
            "refactor", "redesign", "migrate", "optimize", "analyze",
        ]
        simple_indicators = [
            "what is", "how to", "explain", "simple", "quick", "basic",
            "just", "only", "single", "one",
        ]

        prompt_lower = prompt.lower()
        complex_count = sum(1 for i in complex_indicators if i in prompt_lower)
        simple_count = sum(1 for i in simple_indicators if i in prompt_lower)

        if complex_count >= 2 or word_count > 100:
            return "complex"
        elif simple_count >= 1 and word_count < 30:
            return "simple"
        else:
            return "moderate"

    def _should_delegate(self, task_type: str, prompt: str) -> bool:
        """Determine whether a task should be delegated to a sub-agent.

        Args:
            task_type: The classified task type.
            prompt: The original prompt.

        Returns:
            True if delegation is recommended.
        """
        # Tasks that should always be delegated
        delegation_types = {
            TaskType.CODE.value,
            TaskType.SCRAPING.value,
            TaskType.MONITORING.value,
            TaskType.TOOL_CREATION.value,
            TaskType.SKILL_CREATION.value,
        }

        if task_type in delegation_types:
            return True

        # Complex tasks should be delegated
        complexity = self._assess_complexity(prompt)
        if complexity == "complex":
            return True

        return False

    def _get_recommended_agent(self, task_type: str, complexity: str) -> str:
        """Get the recommended agent for a task type.

        Args:
            task_type: The task type.
            complexity: The assessed complexity.

        Returns:
            The recommended agent type string.
        """
        agent_mapping = {
            TaskType.CODE.value: AgentType.CODER.value,
            TaskType.RESEARCH.value: AgentType.SUPERVISOR.value,
            TaskType.ANALYSIS.value: AgentType.DATA_ANALYST.value,
            TaskType.CREATIVE.value: AgentType.MAIN.value,
            TaskType.SCRAPING.value: AgentType.SUPERVISOR.value,
            TaskType.MONITORING.value: AgentType.CLOUD_OPS.value,
            TaskType.TOOL_CREATION.value: AgentType.TOOL_SMITH.value,
            TaskType.SKILL_CREATION.value: AgentType.SKILL_SMITH.value,
            TaskType.GENERAL.value: AgentType.MAIN.value,
        }
        return agent_mapping.get(task_type, AgentType.MAIN.value)

    async def _delegate_to_supervisor(
        self,
        prompt: str,
        task_type: str,
        context: Optional[dict[str, Any]] = None,
    ) -> TaskResult:
        """Delegate a task to the supervisor agent.

        Args:
            prompt: The task prompt.
            task_type: The classified task type.
            context: Optional additional context.

        Returns:
            The task result from the sub-agent.
        """
        if self._supervisor is None:
            return TaskResult(
                taskId="",
                status=TaskStatus.FAILED,
                output="",
                error="No supervisor agent available for delegation",
                modelUsed="none",
                tokensUsed=0,
                durationMs=0,
            )

        delegation_context = {
            "task_type": task_type,
            "recommended_agent": self._get_recommended_agent(
                task_type, self._assess_complexity(prompt)
            ),
            **(context or {}),
        }

        return await self._supervisor.run(prompt, delegation_context)

    async def tree_of_thought(
        self,
        prompt: str,
        num_thoughts: int = 3,
        max_depth: int = 3,
    ) -> dict[str, Any]:
        """Apply Tree-of-Thought reasoning to explore multiple solution paths.

        Generates multiple candidate thoughts at each step, evaluates them,
        and explores the most promising paths. Useful for complex problems
        with multiple viable approaches.

        Args:
            prompt: The problem to solve.
            num_thoughts: Number of candidate thoughts per step.
            max_depth: Maximum depth of the thought tree.

        Returns:
            Dict with the best solution, all explored paths, and evaluation.
        """
        if self._llm_client is None:
            return {"error": "No LLM client available", "solution": ""}

        # Generate initial thoughts
        thoughts = await self._generate_thoughts(prompt, num_thoughts)

        # Evaluate and select the best
        best_thought = await self._evaluate_thoughts(prompt, thoughts)

        # Expand the best thought
        current_prompt = f"{prompt}\n\nCurrent approach: {best_thought}"
        solution_path = [best_thought]

        for depth in range(1, max_depth):
            next_thoughts = await self._generate_thoughts(current_prompt, num_thoughts)
            best_next = await self._evaluate_thoughts(current_prompt, next_thoughts)
            solution_path.append(best_next)
            current_prompt = f"{current_prompt}\nContinuing: {best_next}"

        # Final synthesis
        synthesis_prompt = (
            f"Original problem: {prompt}\n\n"
            f"Solution path:\n" + "\n".join(f"{i+1}. {s}" for i, s in enumerate(solution_path)) + "\n\n"
            "Provide a final, comprehensive solution based on this reasoning path."
        )
        response = await self._llm_client.complete(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": synthesis_prompt},
            ]
        )

        return {
            "solution": response.content,
            "thought_tree": solution_path,
            "depth_explored": max_depth,
        }

    async def _generate_thoughts(self, prompt: str, num_thoughts: int) -> list[str]:
        """Generate multiple candidate thoughts for a problem.

        Args:
            prompt: The problem or current state.
            num_thoughts: Number of candidate thoughts to generate.

        Returns:
            List of candidate thought strings.
        """
        thought_prompt = f"""\
Generate {num_thoughts} different approaches to solve this problem.
Each approach should be distinct and viable.

Problem: {prompt}

Format: Number each approach (1, 2, 3, etc.) and provide a brief description."""

        response = await self._llm_client.complete(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": thought_prompt},
            ],
            max_tokens=500,
            temperature=0.8,
        )

        # Parse numbered approaches
        thoughts: list[str] = []
        for line in response.content.split("\n"):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith("-")):
                # Remove the number/bullet prefix
                cleaned = line.lstrip("0123456789.-) ")
                if cleaned:
                    thoughts.append(cleaned)

        return thoughts[:num_thoughts]

    async def _evaluate_thoughts(self, prompt: str, thoughts: list[str]) -> str:
        """Evaluate candidate thoughts and select the best one.

        Args:
            prompt: The original problem.
            thoughts: Candidate thoughts to evaluate.

        Returns:
            The best thought.
        """
        if len(thoughts) <= 1:
            return thoughts[0] if thoughts else ""

        eval_prompt = f"""\
Which of these approaches is most promising for solving the problem?

Problem: {prompt}

Approaches:
""" + "\n".join(f"{i+1}. {t}" for i, t in enumerate(thoughts)) + "\n\nRespond with ONLY the number of the best approach."

        response = await self._llm_client.complete(
            [
                {"role": "system", "content": "You are an evaluation assistant. Pick the best approach."},
                {"role": "user", "content": eval_prompt},
            ],
            max_tokens=10,
            temperature=0.1,
        )

        # Parse the selection
        content = response.content.strip()
        for char in content:
            if char.isdigit():
                idx = int(char) - 1
                if 0 <= idx < len(thoughts):
                    return thoughts[idx]

        # Fallback: return the first thought
        return thoughts[0]
