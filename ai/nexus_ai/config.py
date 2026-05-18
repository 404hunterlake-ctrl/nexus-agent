"""
Configuration Module — Environment-driven configuration for the AI layer.

All settings are read from environment variables with sensible defaults.
The config is loaded once at startup and shared across all modules.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMConfig:
    """Configuration for a single LLM provider endpoint."""

    provider: str
    base_url: str
    api_key: str
    model_name: str
    max_tokens: int = 4096
    temperature: float = 0.7
    timeout_seconds: int = 120
    max_retries: int = 3


@dataclass
class IPCConfig:
    """Configuration for IPC connection to the Rust core."""

    socket_path: str = "/tmp/nexus_core.sock"
    reconnect_interval_ms: int = 2000
    max_reconnect_attempts: int = 30
    request_timeout_ms: int = 30000


@dataclass
class MemoryConfig:
    """Configuration for memory subsystems."""

    working_max_entries: int = 100
    short_term_max_summaries: int = 50
    short_term_max_age_hours: int = 24
    long_term_max_facts: int = 10000
    long_term_confidence_threshold: float = 0.5


@dataclass
class AgentConfig:
    """Configuration for agent behavior."""

    max_react_iterations: int = 15
    reflection_enabled: bool = True
    task_decomposition_max_depth: int = 3
    default_timeout_ms: int = 120000
    sandbox_enabled: bool = True
    sandbox_command: str = "python3"
    sandbox_timeout_seconds: int = 30


@dataclass
class RAGConfig:
    """Configuration for RAG subsystem."""

    chunk_size: int = 512
    chunk_overlap: int = 64
    chunking_strategy: str = "paragraph"  # paragraph | fixed | semantic
    max_results: int = 5
    relevance_threshold: float = 0.3


@dataclass
class NexusAIConfig:
    """Top-level configuration object for the entire AI layer."""

    service_name: str = "nexus-ai"
    log_level: str = "INFO"
    ipc: IPCConfig = field(default_factory=IPCConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)
    llm_providers: list[LLMConfig] = field(default_factory=list)
    default_model: str = "gpt-4o-mini"


def _load_llm_providers() -> list[LLMConfig]:
    """Load LLM provider configurations from environment variables.

    Environment variables are expected in the format:
        NEXUS_LLM_<INDEX>_<FIELD>=value

    For example:
        NEXUS_LLM_0_PROVIDER=openai
        NEXUS_LLM_0_BASE_URL=https://api.openai.com/v1
        NEXUS_LLM_0_API_KEY=sk-...
        NEXUS_LLM_0_MODEL=gpt-4o-mini

    Alternatively, a single default provider can be configured with:
        OPENAI_API_KEY=sk-...
        OPENAI_BASE_URL=https://api.openai.com/v1  (optional)
        OPENAI_MODEL=gpt-4o-mini  (optional)
    """
    providers: list[LLMConfig] = []

    # Check for indexed providers
    index = 0
    while True:
        prefix = f"NEXUS_LLM_{index}_"
        provider = os.environ.get(f"{prefix}PROVIDER")
        if provider is None:
            break
        providers.append(
            LLMConfig(
                provider=provider,
                base_url=os.environ.get(f"{prefix}BASE_URL", "https://api.openai.com/v1"),
                api_key=os.environ.get(f"{prefix}API_KEY", ""),
                model_name=os.environ.get(f"{prefix}MODEL", "gpt-4o-mini"),
                max_tokens=int(os.environ.get(f"{prefix}MAX_TOKENS", "4096")),
                temperature=float(os.environ.get(f"{prefix}TEMPERATURE", "0.7")),
                timeout_seconds=int(os.environ.get(f"{prefix}TIMEOUT", "120")),
                max_retries=int(os.environ.get(f"{prefix}MAX_RETRIES", "3")),
            )
        )
        index += 1

    # Fallback: single OpenAI-compatible provider
    if not providers:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if api_key:
            providers.append(
                LLMConfig(
                    provider=os.environ.get("OPENAI_PROVIDER", "openai"),
                    base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                    api_key=api_key,
                    model_name=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                )
            )

    return providers


def load_config() -> NexusAIConfig:
    """Load the full AI layer configuration from environment variables."""
    ipc_config = IPCConfig(
        socket_path=os.environ.get("NEXUS_IPC_SOCKET_PATH", "/tmp/nexus_core.sock"),
        reconnect_interval_ms=int(os.environ.get("NEXUS_IPC_RECONNECT_MS", "2000")),
        max_reconnect_attempts=int(os.environ.get("NEXUS_IPC_MAX_RECONNECT", "30")),
        request_timeout_ms=int(os.environ.get("NEXUS_IPC_TIMEOUT_MS", "30000")),
    )

    memory_config = MemoryConfig(
        working_max_entries=int(os.environ.get("NEXUS_MEMORY_WORKING_MAX", "100")),
        short_term_max_summaries=int(os.environ.get("NEXUS_MEMORY_ST_MAX", "50")),
        short_term_max_age_hours=int(os.environ.get("NEXUS_MEMORY_ST_AGE_HRS", "24")),
        long_term_max_facts=int(os.environ.get("NEXUS_MEMORY_LT_MAX", "10000")),
        long_term_confidence_threshold=float(
            os.environ.get("NEXUS_MEMORY_LT_CONFIDENCE", "0.5")
        ),
    )

    agent_config = AgentConfig(
        max_react_iterations=int(os.environ.get("NEXUS_AGENT_MAX_ITER", "15")),
        reflection_enabled=os.environ.get("NEXUS_AGENT_REFLECTION", "true").lower() == "true",
        task_decomposition_max_depth=int(os.environ.get("NEXUS_AGENT_MAX_DEPTH", "3")),
        default_timeout_ms=int(os.environ.get("NEXUS_AGENT_TIMEOUT_MS", "120000")),
        sandbox_enabled=os.environ.get("NEXUS_SANDBOX_ENABLED", "true").lower() == "true",
        sandbox_command=os.environ.get("NEXUS_SANDBOX_CMD", "python3"),
        sandbox_timeout_seconds=int(os.environ.get("NEXUS_SANDBOX_TIMEOUT", "30")),
    )

    rag_config = RAGConfig(
        chunk_size=int(os.environ.get("NEXUS_RAG_CHUNK_SIZE", "512")),
        chunk_overlap=int(os.environ.get("NEXUS_RAG_CHUNK_OVERLAP", "64")),
        chunking_strategy=os.environ.get("NEXUS_RAG_STRATEGY", "paragraph"),
        max_results=int(os.environ.get("NEXUS_RAG_MAX_RESULTS", "5")),
        relevance_threshold=float(os.environ.get("NEXUS_RAG_THRESHOLD", "0.3")),
    )

    return NexusAIConfig(
        service_name=os.environ.get("NEXUS_AI_SERVICE_NAME", "nexus-ai"),
        log_level=os.environ.get("NEXUS_LOG_LEVEL", "INFO"),
        ipc=ipc_config,
        memory=memory_config,
        agent=agent_config,
        rag=rag_config,
        llm_providers=_load_llm_providers(),
        default_model=os.environ.get("NEXUS_DEFAULT_MODEL", "gpt-4o-mini"),
    )


# Global config singleton — loaded on first import
_config: Optional[NexusAIConfig] = None


def get_config() -> NexusAIConfig:
    """Return the global configuration, loading it on first access."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reset_config() -> None:
    """Reset the global config (useful for testing)."""
    global _config
    _config = None
