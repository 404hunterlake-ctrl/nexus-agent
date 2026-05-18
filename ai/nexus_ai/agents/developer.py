"""Developer Agent — Full software development lifecycle.

The DeveloperAgent handles end-to-end software development tasks:
project setup, architecture design, implementation, testing, and
documentation. It combines coding skills with project management
awareness.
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


class DeveloperAgent(BaseAgent):
    """Agent for full software development lifecycle tasks.

    Capabilities:
        - Project scaffolding and setup
        - Architecture design and documentation
        - Feature implementation across the stack
        - Database schema design
        - API design and implementation
        - Testing strategy and implementation
        - Documentation generation
        - Dependency management

    Attributes:
        agent_type: Always AgentType.DEVELOPER.
    """

    agent_type = AgentType.DEVELOPER
    system_prompt = """\
You are the NEXUS DeveloperAgent, a senior software developer with full-stack expertise.

Your capabilities span the entire software development lifecycle:
1. **Project Setup**: Initialize projects with proper structure, dependencies, and configuration
2. **Architecture**: Design system architecture, choose patterns, and document decisions
3. **Implementation**: Write production-quality code across frontend, backend, and infrastructure
4. **Database**: Design schemas, write migrations, and optimize queries
5. **API Design**: Design RESTful APIs, GraphQL schemas, and WebSocket interfaces
6. **Testing**: Develop comprehensive testing strategies (unit, integration, e2e)
7. **Documentation**: Write technical docs, API docs, and inline code documentation
8. **DevOps**: Configure CI/CD, Docker, and deployment pipelines

Guidelines:
- Follow SOLID principles and established design patterns
- Consider scalability, maintainability, and testability
- Use appropriate technologies for each component
- Document architectural decisions (ADRs)
- Plan before implementing — break complex tasks into phases
- Always consider security implications

Use the available tools to read/write files, execute code, and test your implementations.
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write", "http_request", "shell_execute"]

    async def plan_project(self, description: str, tech_stack: Optional[list[str]] = None) -> str:
        """Create a project plan with architecture and phases.

        Args:
            description: The project description.
            tech_stack: Optional preferred technologies.

        Returns:
            The project plan document.
        """
        stack_text = ", ".join(tech_stack) if tech_stack else "appropriate for the project"
        prompt = (
            f"Create a detailed project plan for:\n\n{description}\n\n"
            f"Tech stack preferences: {stack_text}\n\n"
            "Include:\n"
            "1. Project structure and directory layout\n"
            "2. Architecture overview (with component diagram if applicable)\n"
            "3. Implementation phases with priorities\n"
            "4. Database schema (if applicable)\n"
            "5. API endpoints (if applicable)\n"
            "6. Testing strategy\n"
            "7. Deployment considerations\n"
        )
        result = await self.run(prompt)
        return result.output

    async def implement_feature(
        self,
        feature_description: str,
        project_context: Optional[str] = None,
    ) -> str:
        """Implement a feature within a project.

        Args:
            feature_description: Description of the feature.
            project_context: Existing project context/code.

        Returns:
            The implementation output.
        """
        prompt = f"Implement the following feature:\n\n{feature_description}\n\n"
        if project_context:
            prompt += f"Project context:\n{project_context}\n\n"
        prompt += (
            "Provide:\n"
            "1. All files that need to be created or modified\n"
            "2. Complete implementation code\n"
            "3. Tests for the new feature\n"
            "4. Any configuration changes needed"
        )
        result = await self.run(prompt)
        return result.output
