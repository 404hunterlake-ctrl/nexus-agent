"""SkillSmith Agent — Dynamically creates new skills and workflows.

The SkillSmithAgent creates multi-step skills that combine existing tools
into coherent workflows. Unlike ToolSmith (which creates single tools),
SkillSmith creates complex capabilities that orchestrate multiple tools
and LLM calls.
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
from nexus_ai.skills.base import BaseSkill, SkillContext, SkillResult
from nexus_ai.skills.registry import SkillDefinition, SkillRegistry
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class SkillSmithAgent(BaseAgent):
    """Agent that dynamically creates new skills (multi-step workflows).

    Capabilities:
        - Design skill workflows that combine multiple tools
        - Generate Python code for skill implementations
        - Register skills in the skill registry
        - Test skill execution
        - Refine and improve existing skills

    Attributes:
        agent_type: Always AgentType.SKILL_SMITH.
    """

    agent_type = AgentType.SKILL_SMITH
    system_prompt = """\
You are the NEXUS SkillSmithAgent, an expert at creating multi-step skills and workflows.

Your responsibilities:
1. **Skill Design**: Design workflows that combine tools and LLM calls into coherent skills
2. **Code Generation**: Write Python classes implementing the BaseSkill interface
3. **Registration**: Register skills in the NEXUS skill registry
4. **Testing**: Test newly created skills
5. **Refinement**: Improve existing skills based on feedback

Guidelines for skill creation:
- Skills should have clear, descriptive names
- Each skill should focus on a specific capability
- Skills can use tools, LLM calls, and decision logic
- Include proper error handling at each step
- Skills should be composable — they can call other skills
- Provide clear documentation of what each step does

A skill class should look like:
```python
class MySkill(BaseSkill):
    name = "my_skill"
    description = "What this skill does"
    required_tools = ["tool1", "tool2"]
    required_parameters = ["param1"]

    async def execute(self, context: SkillContext) -> SkillResult:
        # Step 1: Use LLM to plan
        plan = await self._call_llm(context, "Plan the approach")

        # Step 2: Execute tools
        result = await self._call_tool(context, "tool1", {"arg": "value"})

        # Step 3: Process and return
        return SkillResult(success=True, output="Result")
```
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write"]

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        tool_registry: Optional[ToolRegistry] = None,
        working_memory: Optional[WorkingMemory] = None,
        short_term_memory: Optional[ShortTermMemory] = None,
        long_term_memory: Optional[LongTermMemory] = None,
        skill_registry: Optional[SkillRegistry] = None,
    ) -> None:
        super().__init__(
            llm_client=llm_client,
            tool_registry=tool_registry,
            working_memory=working_memory,
            short_term_memory=short_term_memory,
            long_term_memory=long_term_memory,
        )
        self._skill_registry = skill_registry or SkillRegistry()

    async def create_skill(self, description: str, category: str = "dynamic") -> SkillDefinition:
        """Create a new skill from a description.

        Args:
            description: What the skill should accomplish.
            category: Skill category.

        Returns:
            The registered SkillDefinition.
        """
        # Generate the skill implementation using the LLM
        skill_class_code = await self._generate_skill_code(description, category)

        # Dynamically create and register the skill
        skill_instance = self._load_skill_class(skill_class_code)

        if skill_instance:
            definition = SkillDefinition(
                name=skill_instance.name,
                description=skill_instance.description,
                category=category,
                required_tools=skill_instance.required_tools,
                required_parameters=skill_instance.required_parameters,
                skill_instance=skill_instance,
            )
            self._skill_registry.register(definition)
            logger.info("Created and registered skill: %s", skill_instance.name)
            return definition

        raise RuntimeError("Failed to create skill from generated code")

    async def _generate_skill_code(self, description: str, category: str) -> str:
        """Generate Python code for a skill implementation.

        Args:
            description: What the skill should do.
            category: The skill category.

        Returns:
            The Python code for the skill class.
        """
        if self._llm_client is None:
            raise RuntimeError("LLM client not configured")

        # Get available tools to reference
        available_tools = [t.name for t in self._tool_registry.list_tools()]
        tools_text = ", ".join(available_tools) if available_tools else "none"

        prompt = (
            f"Create a Python skill class for the following purpose:\n\n{description}\n\n"
            f"Available tools: {tools_text}\n\n"
            "The skill must:\n"
            "1. Inherit from BaseSkill\n"
            "2. Set name, description, required_tools, and required_parameters class attributes\n"
            "3. Implement the async execute(self, context: SkillContext) -> SkillResult method\n"
            "4. Use self._call_llm(context, prompt) for LLM calls\n"
            "5. Use self._call_tool(context, tool_name, args) for tool calls\n"
            "6. Return a SkillResult with success, output, and optionally error\n\n"
            "Output ONLY the Python class code, no other text. The class name should be descriptive."
        )

        response = await self._llm_client.complete(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
            max_tokens=2000,
            temperature=0.3,
        )

        content = response.content.strip()
        # Extract code from markdown blocks if present
        if "```python" in content:
            start = content.index("```python") + 9
            end = content.index("```", start)
            content = content[start:end].strip()
        elif "```" in content:
            start = content.index("```") + 3
            end = content.index("```", start)
            content = content[start:end].strip()

        return content

    def _load_skill_class(self, code: str) -> Optional[BaseSkill]:
        """Dynamically load a skill class from generated code.

        Args:
            code: The Python code defining the skill class.

        Returns:
            An instance of the generated skill class, or None on failure.
        """
        import types as pytypes
        import tempfile
        import importlib.util
        import os

        try:
            # Create a temporary module
            module_code = (
                "from nexus_ai.skills.base import BaseSkill, SkillContext, SkillResult\n\n"
                + code
            )

            with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
                f.write(module_code)
                tmp_path = f.name

            try:
                spec = importlib.util.spec_from_file_location("dynamic_skill", tmp_path)
                if spec is None or spec.loader is None:
                    return None

                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)

                # Find the BaseSkill subclass in the module
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type)
                        and issubclass(attr, BaseSkill)
                        and attr is not BaseSkill
                    ):
                        return attr()
            finally:
                os.unlink(tmp_path)

        except Exception as exc:
            logger.error("Failed to load dynamic skill: %s", exc)

        return None
