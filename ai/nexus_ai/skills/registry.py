"""Skill Registry — Register, discover, and manage skills.

The skill registry maintains a catalog of available skills that can be
invoked by agents. Skills are multi-step workflows that combine tools
and LLM reasoning to accomplish complex tasks.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from nexus_ai.skills.base import BaseSkill, SkillContext, SkillResult

logger = logging.getLogger(__name__)


@dataclass
class SkillDefinition:
    """Metadata definition for a registered skill.

    Attributes:
        name: Unique skill name.
        description: Human-readable description.
        category: Category for grouping (e.g., "research", "coding").
        required_tools: List of tool names the skill depends on.
        required_parameters: List of required parameter names.
        skill_instance: The actual skill implementation.
    """

    name: str
    description: str
    category: str = "general"
    required_tools: list[str] = field(default_factory=list)
    required_parameters: list[str] = field(default_factory=list)
    skill_instance: Optional[BaseSkill] = None


class SkillRegistry:
    """Central registry for managing skills.

    Provides skill registration, discovery, and execution. Skills are
    registered with their metadata and implementation class.

    Usage:
        registry = SkillRegistry()
        registry.register(SkillDefinition(
            name="research_topic",
            description="Research a topic using web search and summarization",
            category="research",
            skill_instance=ResearchSkill(),
        ))
        result = await registry.execute("research_topic", context)
    """

    def __init__(self) -> None:
        self._skills: dict[str, SkillDefinition] = {}

    def register(self, definition: SkillDefinition) -> None:
        """Register a skill in the registry.

        Args:
            definition: The skill definition to register.
        """
        self._skills[definition.name] = definition
        logger.info("Registered skill: %s (%s)", definition.name, definition.category)

    def unregister(self, name: str) -> bool:
        """Remove a skill from the registry.

        Args:
            name: The skill name to remove.

        Returns:
            True if found and removed.
        """
        if name in self._skills:
            del self._skills[name]
            return True
        return False

    def get(self, name: str) -> Optional[SkillDefinition]:
        """Get a skill definition by name.

        Args:
            name: The skill name.

        Returns:
            The SkillDefinition if found, None otherwise.
        """
        return self._skills.get(name)

    def list_skills(self, category: Optional[str] = None) -> list[SkillDefinition]:
        """List all registered skills, optionally filtered by category.

        Args:
            category: Optional category filter.

        Returns:
            List of skill definitions.
        """
        skills = list(self._skills.values())
        if category:
            skills = [s for s in skills if s.category == category]
        return sorted(skills, key=lambda s: s.name)

    async def execute(self, name: str, context: SkillContext) -> SkillResult:
        """Execute a skill by name.

        Args:
            name: The skill to execute.
            context: The execution context.

        Returns:
            The SkillResult.

        Raises:
            KeyError: If the skill is not found.
        """
        definition = self._skills.get(name)
        if definition is None:
            return SkillResult(success=False, error=f"Skill not found: {name}")

        if definition.skill_instance is None:
            return SkillResult(success=False, error=f"Skill '{name}' has no implementation")

        return await definition.skill_instance.safe_execute(context)

    def find_relevant(self, query: str, limit: int = 5) -> list[SkillDefinition]:
        """Find skills relevant to a query using keyword matching.

        Args:
            query: The search query.
            limit: Maximum number of results.

        Returns:
            List of relevant skill definitions.
        """
        query_terms = set(query.lower().split())
        scored: list[tuple[int, SkillDefinition]] = []

        for skill in self._skills.values():
            desc_terms = set(skill.description.lower().split())
            name_terms = set(skill.name.lower().replace("_", " ").split())
            all_terms = desc_terms | name_terms
            overlap = len(query_terms & all_terms)
            if overlap > 0:
                scored.append((overlap, skill))

        scored.sort(key=lambda x: -x[0])
        return [s for _, s in scored[:limit]]

    @property
    def size(self) -> int:
        """Number of registered skills."""
        return len(self._skills)

    def summary(self) -> dict[str, Any]:
        """Return a summary of the registry."""
        categories: dict[str, int] = {}
        for skill in self._skills.values():
            categories[skill.category] = categories.get(skill.category, 0) + 1
        return {
            "total_skills": self.size,
            "categories": categories,
        }
