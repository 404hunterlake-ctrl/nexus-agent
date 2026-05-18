"""Provider Registry — Manages multiple LLM model endpoints.

The registry maintains a catalog of available model providers with their
configurations, health status, and routing metadata. It supports dynamic
registration, health checks, and intelligent model selection based on
task requirements.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

import httpx
from pydantic import BaseModel

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import ModelStrength, ModelTier, EndpointType  # noqa: E402

logger = logging.getLogger(__name__)


class ProviderConfig(BaseModel):
    """Configuration for a single LLM provider endpoint."""

    provider_id: str
    display_name: str
    base_url: str
    api_key: str = ""
    model_id: str
    tier: ModelTier = ModelTier.PAID
    strengths: list[ModelStrength] = []
    cost_per_1m_tokens: float = 0.0
    rate_limit_per_min: int = 60
    rate_limit_per_day: int = 10000
    max_tokens: int = 4096
    default_temperature: float = 0.7
    timeout_seconds: int = 120
    max_retries: int = 3
    available: bool = True
    endpoint_type: EndpointType = EndpointType.API
    priority: int = 0  # Higher = preferred when multiple models match


@dataclass
class ProviderHealth:
    """Health status tracking for a provider endpoint."""

    provider_id: str
    is_healthy: bool = True
    last_check_time: float = 0.0
    consecutive_failures: int = 0
    total_requests: int = 0
    total_errors: int = 0
    avg_latency_ms: float = 0.0
    last_error: Optional[str] = None

    def record_success(self, latency_ms: float) -> None:
        """Record a successful request."""
        self.consecutive_failures = 0
        self.total_requests += 1
        self.last_check_time = time.time()
        # Exponential moving average for latency
        alpha = 0.3
        self.avg_latency_ms = alpha * latency_ms + (1 - alpha) * self.avg_latency_ms

    def record_failure(self, error: str) -> None:
        """Record a failed request."""
        self.consecutive_failures += 1
        self.total_requests += 1
        self.total_errors += 1
        self.last_error = error
        self.last_check_time = time.time()
        # Mark unhealthy after 3 consecutive failures
        if self.consecutive_failures >= 3:
            self.is_healthy = False

    def check_recovery(self) -> None:
        """Check if an unhealthy provider should be retried."""
        if not self.is_healthy:
            # Allow retry after 60 seconds
            if time.time() - self.last_check_time > 60:
                self.is_healthy = True
                self.consecutive_failures = 0
                logger.info("Provider %s recovered", self.provider_id)


class ProviderRegistry:
    """Registry of available LLM providers with health tracking and routing.

    Manages a collection of provider configurations, tracks their health,
    and supports intelligent model selection based on task requirements.

    Usage:
        registry = ProviderRegistry()
        registry.register(ProviderConfig(
            provider_id="openai-gpt4",
            display_name="GPT-4o",
            base_url="https://api.openai.com/v1",
            api_key="sk-...",
            model_id="gpt-4o",
            tier=ModelTier.PAID,
            strengths=[ModelStrength.REASONING, ModelStrength.CODE],
        ))
        best = registry.select_model(strengths=[ModelStrength.CODE])
    """

    def __init__(self) -> None:
        self._providers: dict[str, ProviderConfig] = {}
        self._health: dict[str, ProviderHealth] = {}

    def register(self, config: ProviderConfig) -> None:
        """Register a new provider or update an existing one.

        Args:
            config: The provider configuration to register.
        """
        self._providers[config.provider_id] = config
        if config.provider_id not in self._health:
            self._health[config.provider_id] = ProviderHealth(provider_id=config.provider_id)
        logger.info("Registered provider: %s (%s)", config.provider_id, config.display_name)

    def unregister(self, provider_id: str) -> None:
        """Remove a provider from the registry.

        Args:
            provider_id: The ID of the provider to remove.
        """
        self._providers.pop(provider_id, None)
        self._health.pop(provider_id, None)
        logger.info("Unregistered provider: %s", provider_id)

    def get(self, provider_id: str) -> Optional[ProviderConfig]:
        """Get a provider configuration by ID.

        Args:
            provider_id: The provider ID to look up.

        Returns:
            The ProviderConfig if found, None otherwise.
        """
        return self._providers.get(provider_id)

    def get_health(self, provider_id: str) -> Optional[ProviderHealth]:
        """Get the health status of a provider.

        Args:
            provider_id: The provider ID to look up.

        Returns:
            The ProviderHealth if found, None otherwise.
        """
        return self._health.get(provider_id)

    def list_providers(self, healthy_only: bool = False) -> list[ProviderConfig]:
        """List all registered providers.

        Args:
            healthy_only: If True, only return providers with healthy status.

        Returns:
            List of provider configurations.
        """
        providers = list(self._providers.values())
        if healthy_only:
            providers = [
                p for p in providers
                if p.available and self._health.get(p.provider_id, ProviderHealth(provider_id=p.provider_id)).is_healthy
            ]
        return sorted(providers, key=lambda p: p.priority, reverse=True)

    def select_model(
        self,
        strengths: Optional[list[ModelStrength]] = None,
        tier: Optional[ModelTier] = None,
        prefer_cheapest: bool = False,
        model_id: Optional[str] = None,
    ) -> Optional[ProviderConfig]:
        """Select the best available model for the given requirements.

        Selection priority:
            1. Exact model_id match (if specified)
            2. Required strength match
            3. Tier match
            4. Cost optimization (if prefer_cheapest)
            5. Provider priority
            6. Health status

        Args:
            strengths: Required model strengths (e.g., CODE, REASONING).
            tier: Required pricing tier.
            prefer_cheapest: Prefer cheaper models when multiple match.
            model_id: Specific model ID to select.

        Returns:
            The best matching ProviderConfig, or None if no match.
        """
        candidates = self.list_providers(healthy_only=True)

        # Exact model match
        if model_id:
            for p in candidates:
                if p.model_id == model_id:
                    return p
            # Not found among healthy — try all
            for p in self._providers.values():
                if p.model_id == model_id and p.available:
                    return p
            return None

        # Filter by tier
        if tier:
            candidates = [p for p in candidates if p.tier == tier]

        # Filter by strengths
        if strengths:
            scored = []
            for p in candidates:
                overlap = len(set(p.strengths) & set(strengths))
                if overlap > 0:
                    scored.append((overlap, p))
            if scored:
                scored.sort(key=lambda x: (-x[0], -x[1].priority))
                candidates = [s[1] for s in scored]
            else:
                # No strength match — fall back to all candidates
                pass

        if not candidates:
            return None

        if prefer_cheapest:
            candidates.sort(key=lambda p: p.cost_per_1m_tokens)

        return candidates[0]

    def record_request_result(
        self, provider_id: str, success: bool, latency_ms: float = 0.0, error: str = ""
    ) -> None:
        """Record the result of a request to a provider.

        Args:
            provider_id: The provider that handled the request.
            success: Whether the request succeeded.
            latency_ms: Request latency in milliseconds.
            error: Error message if the request failed.
        """
        health = self._health.get(provider_id)
        if health is None:
            return
        if success:
            health.record_success(latency_ms)
        else:
            health.record_failure(error)

    async def health_check_all(self) -> dict[str, bool]:
        """Run a health check on all registered providers.

        Sends a lightweight request to each provider's base URL to verify
        connectivity. Updates health status accordingly.

        Returns:
            Dict mapping provider_id to health status (True = healthy).
        """
        results: dict[str, bool] = {}
        tasks = []
        for pid, config in self._providers.items():
            tasks.append(self._check_provider(pid, config))
        check_results = await asyncio.gather(*tasks, return_exceptions=True)

        for pid, result in zip(self._providers.keys(), check_results):
            if isinstance(result, Exception):
                results[pid] = False
                health = self._health.get(pid)
                if health:
                    health.is_healthy = False
            else:
                results[pid] = result

        return results

    async def _check_provider(self, provider_id: str, config: ProviderConfig) -> bool:
        """Check a single provider's health.

        Args:
            provider_id: The provider to check.
            config: The provider configuration.

        Returns:
            True if the provider is reachable.
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Try to hit the models endpoint as a health check
                url = f"{config.base_url.rstrip('/')}/models"
                headers = {}
                if config.api_key:
                    headers["Authorization"] = f"Bearer {config.api_key}"
                response = await client.get(url, headers=headers)
                healthy = response.status_code < 500
                health = self._health.get(provider_id)
                if health:
                    health.is_healthy = healthy
                    health.last_check_time = time.time()
                    if healthy:
                        health.consecutive_failures = 0
                return healthy
        except Exception:
            health = self._health.get(provider_id)
            if health:
                health.is_healthy = False
                health.last_check_time = time.time()
            return False

    def load_defaults(self) -> None:
        """Load default provider configurations for common services.

        These are template configurations without API keys. Users must
        provide their own API keys via environment variables.
        """
        defaults = [
            ProviderConfig(
                provider_id="openai-gpt4o",
                display_name="GPT-4o",
                base_url="https://api.openai.com/v1",
                model_id="gpt-4o",
                tier=ModelTier.PAID,
                strengths=[ModelStrength.REASONING, ModelStrength.CODE, ModelStrength.GENERAL],
                cost_per_1m_tokens=2.50,
                rate_limit_per_min=500,
                rate_limit_per_day=100000,
                max_tokens=4096,
                priority=10,
            ),
            ProviderConfig(
                provider_id="openai-gpt4o-mini",
                display_name="GPT-4o Mini",
                base_url="https://api.openai.com/v1",
                model_id="gpt-4o-mini",
                tier=ModelTier.PAID,
                strengths=[ModelStrength.FAST, ModelStrength.GENERAL],
                cost_per_1m_tokens=0.15,
                rate_limit_per_min=500,
                rate_limit_per_day=100000,
                max_tokens=4096,
                priority=8,
            ),
            ProviderConfig(
                provider_id="deepseek-chat",
                display_name="DeepSeek Chat",
                base_url="https://api.deepseek.com/v1",
                model_id="deepseek-chat",
                tier=ModelTier.FREE_CREDIT,
                strengths=[ModelStrength.CODE, ModelStrength.REASONING],
                cost_per_1m_tokens=0.14,
                rate_limit_per_min=60,
                rate_limit_per_day=1000,
                max_tokens=4096,
                priority=7,
            ),
            ProviderConfig(
                provider_id="deepseek-reasoner",
                display_name="DeepSeek Reasoner",
                base_url="https://api.deepseek.com/v1",
                model_id="deepseek-reasoner",
                tier=ModelTier.FREE_CREDIT,
                strengths=[ModelStrength.REASONING],
                cost_per_1m_tokens=0.55,
                rate_limit_per_min=60,
                rate_limit_per_day=1000,
                max_tokens=4096,
                priority=9,
            ),
            ProviderConfig(
                provider_id="groq-llama",
                display_name="Groq Llama 3",
                base_url="https://api.groq.com/openai/v1",
                model_id="llama-3.3-70b-versatile",
                tier=ModelTier.FREE_CREDIT,
                strengths=[ModelStrength.FAST, ModelStrength.GENERAL],
                cost_per_1m_tokens=0.0,
                rate_limit_per_min=30,
                rate_limit_per_day=14400,
                max_tokens=4096,
                priority=6,
            ),
            ProviderConfig(
                provider_id="glm-4-flash",
                display_name="GLM-4 Flash",
                base_url="https://open.bigmodel.cn/api/paas/v4",
                model_id="glm-4-flash",
                tier=ModelTier.FREE_CREDIT,
                strengths=[ModelStrength.FAST, ModelStrength.GENERAL],
                cost_per_1m_tokens=0.0,
                rate_limit_per_min=60,
                rate_limit_per_day=10000,
                max_tokens=4096,
                priority=5,
            ),
        ]
        for config in defaults:
            self.register(config)
