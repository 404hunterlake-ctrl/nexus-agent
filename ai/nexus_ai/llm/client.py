"""Unified LLM Client — OpenAI-compatible API client.

This client works with ANY provider that implements the OpenAI chat completions
API format, including OpenAI, Anthropic (via compatible proxy), DeepSeek, GLM,
Groq, Together AI, and more.

Features:
    - Streaming and non-streaming completions
    - Token counting and usage tracking
    - Automatic retry with exponential backoff
    - Rate limit awareness
    - Multi-turn conversation support
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Optional

from openai import AsyncOpenAI, APIError, APITimeoutError, RateLimitError
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class FinishReason(str, Enum):
    """Reason the model stopped generating."""

    STOP = "stop"
    LENGTH = "length"
    TOOL_CALLS = "tool_calls"
    CONTENT_FILTER = "content_filter"


class TokenUsage(BaseModel):
    """Token usage statistics for a completion."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class LLMResponse(BaseModel):
    """Structured response from the LLM."""

    content: str = ""
    finish_reason: str = ""
    model: str = ""
    usage: TokenUsage = field(default_factory=TokenUsage)
    raw_response: Optional[dict[str, Any]] = None

    class Config:
        arbitrary_types_allowed = True


@dataclass
class TokenTracker:
    """Tracks cumulative token usage across all requests."""

    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_requests: int = 0
    total_errors: int = 0
    start_time: float = field(default_factory=time.time)

    def record(self, usage: TokenUsage) -> None:
        """Record token usage from a single request."""
        self.total_prompt_tokens += usage.prompt_tokens
        self.total_completion_tokens += usage.completion_tokens
        self.total_requests += 1

    def record_error(self) -> None:
        """Record a failed request."""
        self.total_errors += 1

    @property
    def total_tokens(self) -> int:
        """Total tokens consumed."""
        return self.total_prompt_tokens + self.total_completion_tokens

    @property
    def elapsed_seconds(self) -> float:
        """Seconds since the tracker was created."""
        return time.time() - self.start_time

    def summary(self) -> dict[str, Any]:
        """Return a summary of token usage."""
        return {
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_tokens,
            "total_requests": self.total_requests,
            "total_errors": self.total_errors,
            "elapsed_seconds": round(self.elapsed_seconds, 1),
        }


class LLMClient:
    """Unified LLM client for OpenAI-compatible API endpoints.

    Works with any provider that implements the OpenAI chat completions API
    format. Supports streaming, token tracking, retry with backoff, and
    rate limit awareness.

    Args:
        base_url: The API base URL (e.g., "https://api.openai.com/v1").
        api_key: The API key for authentication.
        model: The default model name to use.
        max_tokens: Default maximum tokens in the completion.
        temperature: Default sampling temperature.
        timeout: Request timeout in seconds.
        max_retries: Maximum number of retry attempts on transient errors.

    Usage:
        client = LLMClient(
            base_url="https://api.openai.com/v1",
            api_key="sk-...",
            model="gpt-4o-mini",
        )
        response = await client.complete([{"role": "user", "content": "Hello!"}])
        print(response.content)
    """

    def __init__(
        self,
        base_url: str = "https://api.openai.com/v1",
        api_key: str = "",
        model: str = "gpt-4o-mini",
        max_tokens: int = 4096,
        temperature: float = 0.7,
        timeout: int = 120,
        max_retries: int = 3,
    ) -> None:
        self._model = model
        self._max_tokens = max_tokens
        self._temperature = temperature
        self._max_retries = max_retries
        self._tracker = TokenTracker()

        self._client = AsyncOpenAI(
            api_key=api_key or "sk-placeholder",
            base_url=base_url,
            timeout=timeout,
            max_retries=0,  # We handle retries ourselves
        )

    @property
    def model(self) -> str:
        """The default model name."""
        return self._model

    @property
    def tracker(self) -> TokenTracker:
        """The token usage tracker."""
        return self._tracker

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        tool_choice: Optional[str | dict[str, Any]] = None,
        response_format: Optional[dict[str, Any]] = None,
        stop: Optional[list[str]] = None,
        seed: Optional[int] = None,
    ) -> LLMResponse:
        """Send a chat completion request and return the full response.

        Args:
            messages: List of message dicts with 'role' and 'content' keys.
            model: Override the default model for this request.
            max_tokens: Override the default max tokens.
            temperature: Override the default temperature.
            tools: Optional list of tool definitions for function calling.
            tool_choice: Optional tool choice strategy.
            response_format: Optional response format (e.g., {"type": "json_object"}).
            stop: Optional stop sequences.
            seed: Optional seed for deterministic sampling.

        Returns:
            An LLMResponse with content, usage stats, and metadata.

        Raises:
            APIError: After all retries are exhausted.
        """
        resolved_model = model or self._model
        resolved_max_tokens = max_tokens or self._max_tokens
        resolved_temperature = temperature if temperature is not None else self._temperature

        kwargs: dict[str, Any] = {
            "model": resolved_model,
            "messages": messages,
            "max_tokens": resolved_max_tokens,
            "temperature": resolved_temperature,
        }
        if tools is not None:
            kwargs["tools"] = tools
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice
        if response_format is not None:
            kwargs["response_format"] = response_format
        if stop is not None:
            kwargs["stop"] = stop
        if seed is not None:
            kwargs["seed"] = seed

        last_exception: Optional[Exception] = None

        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.chat.completions.create(**kwargs)
                return self._parse_response(response)
            except RateLimitError as exc:
                last_exception = exc
                wait_time = self._backoff_time(attempt, base=2.0)
                logger.warning(
                    "Rate limited on attempt %d/%d, waiting %.1fs: %s",
                    attempt + 1,
                    self._max_retries + 1,
                    wait_time,
                    exc,
                )
                await asyncio.sleep(wait_time)
            except APITimeoutError as exc:
                last_exception = exc
                wait_time = self._backoff_time(attempt, base=3.0)
                logger.warning(
                    "Timeout on attempt %d/%d, waiting %.1fs: %s",
                    attempt + 1,
                    self._max_retries + 1,
                    wait_time,
                    exc,
                )
                await asyncio.sleep(wait_time)
            except APIError as exc:
                if exc.status_code in (408, 429, 500, 502, 503, 504):
                    last_exception = exc
                    wait_time = self._backoff_time(attempt, base=2.0)
                    logger.warning(
                        "Retryable error %d on attempt %d/%d, waiting %.1fs: %s",
                        exc.status_code,
                        attempt + 1,
                        self._max_retries + 1,
                        wait_time,
                        exc,
                    )
                    await asyncio.sleep(wait_time)
                else:
                    logger.error("Non-retryable API error: %s", exc)
                    self._tracker.record_error()
                    raise
            except Exception as exc:
                last_exception = exc
                logger.error("Unexpected error on attempt %d: %s", attempt + 1, exc)
                self._tracker.record_error()
                raise

        self._tracker.record_error()
        raise last_exception or RuntimeError("All retry attempts exhausted")

    async def stream(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        stop: Optional[list[str]] = None,
    ) -> AsyncIterator[str]:
        """Stream a chat completion, yielding content chunks as they arrive.

        Args:
            messages: List of message dicts.
            model: Override the default model.
            max_tokens: Override the default max tokens.
            temperature: Override the default temperature.
            tools: Optional tool definitions.
            stop: Optional stop sequences.

        Yields:
            String chunks of the response as they arrive.

        Raises:
            APIError: After all retries are exhausted.
        """
        resolved_model = model or self._model
        resolved_max_tokens = max_tokens or self._max_tokens
        resolved_temperature = temperature if temperature is not None else self._temperature

        kwargs: dict[str, Any] = {
            "model": resolved_model,
            "messages": messages,
            "max_tokens": resolved_max_tokens,
            "temperature": resolved_temperature,
            "stream": True,
        }
        if tools is not None:
            kwargs["tools"] = tools
        if stop is not None:
            kwargs["stop"] = stop

        last_exception: Optional[Exception] = None

        for attempt in range(self._max_retries + 1):
            try:
                stream = await self._client.chat.completions.create(**kwargs)
                async for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
                return
            except (RateLimitError, APITimeoutError) as exc:
                last_exception = exc
                wait_time = self._backoff_time(attempt, base=2.0)
                logger.warning("Stream retry on attempt %d: %s", attempt + 1, exc)
                await asyncio.sleep(wait_time)
            except APIError as exc:
                if exc.status_code in (408, 429, 500, 502, 503, 504):
                    last_exception = exc
                    wait_time = self._backoff_time(attempt, base=2.0)
                    await asyncio.sleep(wait_time)
                else:
                    self._tracker.record_error()
                    raise

        self._tracker.record_error()
        raise last_exception or RuntimeError("Stream retries exhausted")

    async def count_tokens(self, text: str, model: Optional[str] = None) -> int:
        """Estimate the token count for a text string.

        Uses a rough heuristic of ~4 characters per token for English text.
        For accurate counts, use a tokenizer like tiktoken.

        Args:
            text: The text to count tokens for.
            model: The model (reserved for future tokenizer selection).

        Returns:
            Estimated token count.
        """
        # Rough heuristic: ~4 chars per token for English text
        # This is a simple approximation; production use should integrate tiktoken
        return max(1, len(text) // 4)

    def _parse_response(self, response: Any) -> LLMResponse:
        """Parse an OpenAI API response into a structured LLMResponse."""
        choice = response.choices[0] if response.choices else None
        content = choice.message.content if choice and choice.message else ""
        finish_reason = choice.finish_reason if choice else ""

        usage = TokenUsage()
        if response.usage:
            usage = TokenUsage(
                prompt_tokens=response.usage.prompt_tokens or 0,
                completion_tokens=response.usage.completion_tokens or 0,
                total_tokens=response.usage.total_tokens or 0,
            )
            self._tracker.record(usage)

        raw = response.model_dump() if hasattr(response, "model_dump") else {}

        return LLMResponse(
            content=content or "",
            finish_reason=finish_reason or "",
            model=response.model or self._model,
            usage=usage,
            raw_response=raw,
        )

    @staticmethod
    def _backoff_time(attempt: int, base: float = 2.0, max_wait: float = 60.0) -> float:
        """Calculate exponential backoff time with jitter.

        Args:
            attempt: The current attempt number (0-indexed).
            base: The base delay in seconds.
            max_wait: Maximum wait time in seconds.

        Returns:
            The backoff time in seconds.
        """
        import random

        delay = min(base * (2 ** attempt), max_wait)
        jitter = random.uniform(0, delay * 0.25)
        return delay + jitter
