"""Free Tier Manager — Manages free-tier model windows and rotation.

Many LLM providers offer free access with rate limits measured in messages
per time window. This module tracks those windows and automatically rotates
to the next available provider when limits are hit.

Supported free tier patterns:
    - Windowed: N messages per X hours (e.g., Claude Web: 3 msgs / 3.5 hrs)
    - Credit-based: N total tokens/messages with periodic refill
    - Unlimited: No practical limit (rate-limited but not windowed)
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import ModelTier, FreeTierStatus  # noqa: E402

logger = logging.getLogger(__name__)


class WindowState(str, Enum):
    """State of a rate-limit window."""

    OPEN = "open"          # Window has remaining capacity
    EXHAUSTED = "exhausted"  # Window is full, waiting for reset
    UNKNOWN = "unknown"     # State cannot be determined


@dataclass
class FreeTierDefinition:
    """Definition of a free tier offer from a provider.

    Attributes:
        provider_id: Unique identifier matching a ProviderConfig.
        model_id: The model identifier for this free tier.
        tier_type: The type of free tier (windowed, credit, unlimited).
        window_messages: Maximum messages per window (for windowed tiers).
        window_hours: Duration of each rate window in hours.
        daily_limit: Maximum messages per day (0 = unlimited).
        monthly_limit: Maximum messages per month (0 = unlimited).
        cooldown_after_exhaust_seconds: Seconds to wait before trying again.
        priority: Selection priority (higher = preferred).
    """

    provider_id: str
    model_id: str
    tier_type: ModelTier = ModelTier.FREE_WINDOWED
    window_messages: int = 10
    window_hours: float = 1.0
    daily_limit: int = 0
    monthly_limit: int = 0
    cooldown_after_exhaust_seconds: float = 30.0
    priority: int = 5


@dataclass
class WindowTracker:
    """Tracks usage within a single rate window.

    Monitors how many messages have been sent in the current window
    and when the window resets.
    """

    window_start_time: float = field(default_factory=time.time)
    messages_in_window: int = 0
    window_messages_limit: int = 10
    window_duration_hours: float = 1.0

    def record_message(self) -> None:
        """Record a message sent in the current window."""
        self._check_reset()
        self.messages_in_window += 1

    def remaining(self) -> int:
        """Return the number of remaining messages in the current window."""
        self._check_reset()
        return max(0, self.window_messages_limit - self.messages_in_window)

    def is_exhausted(self) -> bool:
        """Return whether the current window is exhausted."""
        return self.remaining() <= 0

    def resets_at(self) -> float:
        """Return the Unix timestamp when the current window resets."""
        return self.window_start_time + (self.window_duration_hours * 3600)

    def seconds_until_reset(self) -> float:
        """Return seconds until the current window resets."""
        return max(0.0, self.resets_at() - time.time())

    def _check_reset(self) -> None:
        """Reset the window if the duration has elapsed."""
        if time.time() >= self.resets_at():
            self.window_start_time = time.time()
            self.messages_in_window = 0


@dataclass
class DailyTracker:
    """Tracks daily message counts for a provider."""

    day_start: float = field(default_factory=time.time)
    count: int = 0
    daily_limit: int = 0  # 0 = unlimited

    def record_message(self) -> None:
        """Record a message, resetting the day counter at midnight."""
        self._check_day_reset()
        self.count += 1

    def remaining(self) -> int:
        """Return remaining messages for today."""
        self._check_day_reset()
        if self.daily_limit == 0:
            return 999999
        return max(0, self.daily_limit - self.count)

    def is_exhausted(self) -> bool:
        """Return whether the daily limit is exhausted."""
        return self.daily_limit > 0 and self.count >= self.daily_limit

    def _check_day_reset(self) -> None:
        """Reset if a new day has started."""
        now = time.time()
        if now - self.day_start >= 86400:  # 24 hours
            self.day_start = now
            self.count = 0


class FreeTierManager:
    """Manages free-tier model rotation and window tracking.

    Maintains a pool of free-tier providers, tracks their rate windows,
    and automatically rotates to the next available provider when limits
    are hit. When all windows are exhausted, requests can be queued until
    a window resets.

    Usage:
        manager = FreeTierManager()
        manager.add_tier(FreeTierDefinition(
            provider_id="claude-web",
            model_id="claude-3.5-sonnet",
            tier_type=ModelTier.FREE_WINDOWED,
            window_messages=3,
            window_hours=3.5,
        ))
        provider = manager.get_available_provider()
        if provider:
            # Use this provider
            manager.record_usage(provider.provider_id)
    """

    def __init__(self) -> None:
        self._tiers: dict[str, FreeTierDefinition] = {}
        self._windows: dict[str, WindowTracker] = {}
        self._daily: dict[str, DailyTracker] = {}
        self._queue: list[asyncio.Future[str]] = []
        self._last_used: dict[str, float] = {}

    def add_tier(self, definition: FreeTierDefinition) -> None:
        """Register a free tier definition.

        Args:
            definition: The free tier to register.
        """
        self._tiers[definition.provider_id] = definition
        self._windows[definition.provider_id] = WindowTracker(
            window_messages_limit=definition.window_messages,
            window_duration_hours=definition.window_hours,
        )
        self._daily[definition.provider_id] = DailyTracker(
            daily_limit=definition.daily_limit,
        )
        logger.info(
            "Added free tier: %s (%s, %d msgs / %.1f hrs)",
            definition.provider_id,
            definition.tier_type.value,
            definition.window_messages,
            definition.window_hours,
        )

    def remove_tier(self, provider_id: str) -> None:
        """Remove a free tier definition.

        Args:
            provider_id: The provider to remove.
        """
        self._tiers.pop(provider_id, None)
        self._windows.pop(provider_id, None)
        self._daily.pop(provider_id, None)
        self._last_used.pop(provider_id, None)

    def get_available_provider(
        self,
        preferred_model: Optional[str] = None,
    ) -> Optional[FreeTierDefinition]:
        """Find the best available free-tier provider.

        Selection criteria:
            1. Must have remaining window capacity
            2. Must not be daily-exhausted
            3. Prefer matching model if specified
            4. Prefer providers with most remaining capacity
            5. Prefer higher priority

        Args:
            preferred_model: Optional model ID to prefer.

        Returns:
            The best available FreeTierDefinition, or None.
        """
        available: list[tuple[int, FreeTierDefinition]] = []

        for pid, tier in self._tiers.items():
            window = self._windows.get(pid)
            daily = self._daily.get(pid)
            if window is None or daily is None:
                continue
            if window.is_exhausted() or daily.is_exhausted():
                continue

            # Score: remaining capacity * 1000 + priority
            score = window.remaining() * 1000 + tier.priority
            # Bonus for preferred model
            if preferred_model and tier.model_id == preferred_model:
                score += 100000
            available.append((score, tier))

        if not available:
            return None

        # Sort by score descending
        available.sort(key=lambda x: -x[0])
        return available[0][1]

    def record_usage(self, provider_id: str) -> None:
        """Record that a message was sent through a provider.

        Args:
            provider_id: The provider that was used.
        """
        window = self._windows.get(provider_id)
        daily = self._daily.get(provider_id)
        if window:
            window.record_message()
        if daily:
            daily.record_message()
        self._last_used[provider_id] = time.time()
        logger.debug(
            "Recorded usage for %s (window remaining: %d)",
            provider_id,
            window.remaining() if window else 0,
        )

    def record_error(self, provider_id: str, error: str = "") -> None:
        """Record an error with a provider, potentially marking it as exhausted.

        Args:
            provider_id: The provider that had an error.
            error: The error message.
        """
        # If it's a rate limit error, force the window to exhausted
        if "rate" in error.lower() or "limit" in error.lower() or "429" in error:
            window = self._windows.get(provider_id)
            if window:
                window.messages_in_window = window.window_messages_limit
                logger.warning("Provider %s rate-limited, window exhausted", provider_id)

    def get_status(self, provider_id: str) -> Optional[FreeTierStatus]:
        """Get the current status of a free-tier provider.

        Args:
            provider_id: The provider to check.

        Returns:
            FreeTierStatus with current window info, or None if not found.
        """
        tier = self._tiers.get(provider_id)
        window = self._windows.get(provider_id)
        if tier is None or window is None:
            return None

        from datetime import datetime, timezone
        resets_at_dt = datetime.fromtimestamp(window.resets_at(), tz=timezone.utc)

        return FreeTierStatus(
            modelId=tier.model_id,
            tier=tier.tier_type,
            usedThisPeriod=window.messages_in_window,
            limitThisPeriod=window.window_messages_limit,
            resetsAt=resets_at_dt.isoformat(),
            isAvailable=not window.is_exhausted(),
        )

    def get_all_status(self) -> list[FreeTierStatus]:
        """Get the status of all free-tier providers.

        Returns:
            List of FreeTierStatus objects.
        """
        return [
            status
            for pid in self._tiers
            if (status := self.get_status(pid)) is not None
        ]

    def next_reset_time(self) -> Optional[float]:
        """Find the earliest time any exhausted window will reset.

        Returns:
            Unix timestamp of the next window reset, or None if all are open.
        """
        earliest: Optional[float] = None
        for pid, window in self._windows.items():
            if window.is_exhausted():
                reset_at = window.resets_at()
                if earliest is None or reset_at < earliest:
                    earliest = reset_at
        return earliest

    async def wait_for_available(self, timeout_seconds: float = 300.0) -> Optional[FreeTierDefinition]:
        """Wait until a free-tier provider becomes available.

        Polls at regular intervals until a provider has remaining capacity
        or the timeout is reached.

        Args:
            timeout_seconds: Maximum time to wait in seconds.

        Returns:
            The available FreeTierDefinition, or None if timeout.
        """
        start_time = time.time()
        poll_interval = 5.0  # Check every 5 seconds

        while time.time() - start_time < timeout_seconds:
            provider = self.get_available_provider()
            if provider:
                return provider

            # Calculate how long to wait for the next reset
            next_reset = self.next_reset_time()
            if next_reset:
                wait_seconds = min(next_reset - time.time() + 1.0, poll_interval)
                wait_seconds = max(wait_seconds, 1.0)
            else:
                wait_seconds = poll_interval

            remaining_timeout = timeout_seconds - (time.time() - start_time)
            wait_seconds = min(wait_seconds, remaining_timeout)
            if wait_seconds <= 0:
                break

            logger.info("All free tiers exhausted, waiting %.1fs for reset", wait_seconds)
            await asyncio.sleep(wait_seconds)

        return self.get_available_provider()

    def load_defaults(self) -> None:
        """Load pre-configured free tier definitions for known providers.

        These are approximate limits based on publicly available information.
        Actual limits may vary and should be updated as providers change
        their policies.
        """
        defaults = [
            FreeTierDefinition(
                provider_id="claude-web-sonnet",
                model_id="claude-3.5-sonnet",
                tier_type=ModelTier.FREE_WINDOWED,
                window_messages=3,
                window_hours=3.5,
                daily_limit=20,
                priority=9,
            ),
            FreeTierDefinition(
                provider_id="claude-web-haiku",
                model_id="claude-3-haiku",
                tier_type=ModelTier.FREE_WINDOWED,
                window_messages=5,
                window_hours=1.0,
                daily_limit=50,
                priority=7,
            ),
            FreeTierDefinition(
                provider_id="groq-free",
                model_id="llama-3.3-70b-versatile",
                tier_type=ModelTier.FREE_CREDIT,
                window_messages=30,
                window_hours=1.0,
                daily_limit=14400,
                priority=6,
            ),
            FreeTierDefinition(
                provider_id="deepseek-free",
                model_id="deepseek-chat",
                tier_type=ModelTier.FREE_CREDIT,
                window_messages=10,
                window_hours=1.0,
                daily_limit=500,
                priority=8,
            ),
            FreeTierDefinition(
                provider_id="glm-free",
                model_id="glm-4-flash",
                tier_type=ModelTier.FREE_CREDIT,
                window_messages=30,
                window_hours=1.0,
                daily_limit=10000,
                priority=5,
            ),
            FreeTierDefinition(
                provider_id="together-free",
                model_id="meta-llama/Llama-3-70b-chat-hf",
                tier_type=ModelTier.FREE_CREDIT,
                window_messages=10,
                window_hours=1.0,
                daily_limit=100,
                priority=4,
            ),
        ]
        for definition in defaults:
            self.add_tier(definition)
