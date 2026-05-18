#!/usr/bin/env python3
"""NEXUS AI Layer — Entry Point

Connects to the Rust core via Unix socket and starts the AI agent system.
This is the main entry point for the Python AI layer of the NEXUS
multi-agent platform.

Startup sequence:
    1. Load configuration from environment variables
    2. Initialize the LLM client and provider registry
    3. Register built-in tools
    4. Connect to the Rust core via IPC
    5. Start the message processing loop
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sys
import time
import uuid

# Add shared types to path
_SHARED_DIR = __file__.replace("/ai/run.py", "/shared")
if _SHARED_DIR not in sys.path:
    sys.path.insert(0, _SHARED_DIR)

from nexus_ai.config import get_config, NexusAIConfig
from nexus_ai.ipc.client import IPCClient
from nexus_ai.ipc.message import MessageFramer
from nexus_ai.llm.client import LLMClient
from nexus_ai.llm.provider import ProviderRegistry
from nexus_ai.llm.free_tiers import FreeTierManager
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry
from nexus_ai.tools.builtins import register_builtin_tools
from nexus_ai.agents.main import MainAgent
from nexus_ai.agents.supervisor import SupervisorAgent

from types import MessageType, NexusMessage, TaskRequest, TaskResult, TaskStatus  # noqa: E402

logger = logging.getLogger(__name__)


class NexusAIService:
    """Main service class for the NEXUS AI layer.

    Orchestrates the startup, message processing, and shutdown of
    the Python AI layer. Connects to the Rust core via Unix socket
    and processes incoming task requests using the agent system.

    Attributes:
        config: The loaded configuration.
        ipc_client: The IPC client for communicating with the Rust core.
        main_agent: The primary agent that handles user tasks.
    """

    def __init__(self) -> None:
        self.config = get_config()
        self._setup_logging()

        self.ipc_client = IPCClient(self.config.ipc)
        self._provider_registry = ProviderRegistry()
        self._free_tier_manager = FreeTierManager()
        self._tool_registry = ToolRegistry()
        self._working_memory = WorkingMemory()
        self._short_term_memory = ShortTermMemory()
        self._long_term_memory = LongTermMemory()
        self._llm_client: LLMClient | None = None
        self._main_agent: MainAgent | None = None
        self._running = False

    def _setup_logging(self) -> None:
        """Configure logging based on the configuration."""
        log_level = getattr(logging, self.config.log_level.upper(), logging.INFO)
        logging.basicConfig(
            level=log_level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    async def start(self) -> None:
        """Start the AI layer service.

        Initializes all components, registers tools, creates agents,
        connects to the Rust core, and starts the message loop.
        """
        logger.info("=" * 60)
        logger.info("NEXUS AI Layer v0.1.0 starting...")
        logger.info("=" * 60)

        # 1. Register built-in tools
        register_builtin_tools(self._tool_registry)
        logger.info("Registered %d built-in tools", self._tool_registry.size)

        # 2. Initialize LLM providers
        self._init_llm_providers()

        # 3. Initialize free tier manager
        self._free_tier_manager.load_defaults()
        logger.info("Loaded %d free tier definitions", len(self._free_tier_manager.get_all_status()))

        # 4. Create the LLM client
        self._init_llm_client()

        # 5. Create agents
        self._init_agents()

        # 6. Connect to Rust core
        try:
            await self.ipc_client.connect()
            logger.info("Connected to Rust core")
        except ConnectionError as exc:
            logger.warning("Could not connect to Rust core: %s", exc)
            logger.info("Running in standalone mode (no IPC)")

        # 7. Send startup notification
        await self._send_status("online")

        # 8. Start the main message loop
        self._running = True
        logger.info("AI Layer is ready to process tasks")

        try:
            while self._running:
                # In standalone mode, just keep the service alive
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        finally:
            await self.shutdown()

    def _init_llm_providers(self) -> None:
        """Initialize LLM providers from configuration."""
        self._provider_registry.load_defaults()

        # Register providers from config
        for llm_config in self.config.llm_providers:
            from nexus_ai.llm.provider import ProviderConfig
            from types import ModelTier, ModelStrength, EndpointType

            provider = ProviderConfig(
                provider_id=llm_config.provider,
                display_name=f"{llm_config.provider} ({llm_config.model_name})",
                base_url=llm_config.base_url,
                api_key=llm_config.api_key,
                model_id=llm_config.model_name,
                tier=ModelTier.PAID,
                max_tokens=llm_config.max_tokens,
                timeout_seconds=llm_config.timeout_seconds,
            )
            self._provider_registry.register(provider)

        logger.info(
            "Initialized %d LLM providers",
            len(self._provider_registry.list_providers()),
        )

    def _init_llm_client(self) -> None:
        """Create the primary LLM client."""
        # Try to find a configured provider
        provider = self._provider_registry.select_model()

        if provider and provider.api_key:
            self._llm_client = LLMClient(
                base_url=provider.base_url,
                api_key=provider.api_key,
                model=provider.model_id,
                max_tokens=provider.max_tokens,
                timeout=provider.timeout_seconds,
            )
            logger.info(
                "LLM client initialized: %s (%s)",
                provider.display_name,
                provider.model_id,
            )
        else:
            # Try from config
            if self.config.llm_providers:
                first = self.config.llm_providers[0]
                self._llm_client = LLMClient(
                    base_url=first.base_url,
                    api_key=first.api_key,
                    model=first.model_name,
                    max_tokens=first.max_tokens,
                    timeout=first.timeout_seconds,
                )
                logger.info("LLM client initialized from config: %s", first.model_name)
            else:
                logger.warning(
                    "No LLM providers configured. "
                    "Set OPENAI_API_KEY or NEXUS_LLM_0_* environment variables."
                )
                # Create a placeholder client that will fail gracefully
                self._llm_client = LLMClient(
                    api_key="sk-placeholder",
                    model=self.config.default_model,
                )

    def _init_agents(self) -> None:
        """Initialize the agent system."""
        # Create the supervisor first
        supervisor = SupervisorAgent(
            llm_client=self._llm_client,
            tool_registry=self._tool_registry,
            working_memory=WorkingMemory(),
            short_term_memory=self._short_term_memory,
            long_term_memory=self._long_term_memory,
        )

        # Create the main agent
        self._main_agent = MainAgent(
            llm_client=self._llm_client,
            tool_registry=self._tool_registry,
            working_memory=self._working_memory,
            short_term_memory=self._short_term_memory,
            long_term_memory=self._long_term_memory,
            supervisor=supervisor,
        )

        logger.info("Agent system initialized: MainAgent + SupervisorAgent + 8 sub-agents")

    async def process_task(self, task_request: TaskRequest) -> TaskResult:
        """Process an incoming task request.

        Routes the task through the main agent and returns the result.

        Args:
            task_request: The task to process.

        Returns:
            The task result.
        """
        if self._main_agent is None:
            return TaskResult(
                taskId=task_request.id,
                status=TaskStatus.FAILED,
                output="",
                error="Agent system not initialized",
                modelUsed="none",
                tokensUsed=0,
                durationMs=0,
            )

        logger.info(
            "Processing task: %s (type: %s, priority: %s)",
            task_request.id,
            task_request.task_type.value,
            task_request.priority.value,
        )

        # Build context from the task request
        context = {
            "task_type": task_request.task_type.value,
            "priority": task_request.priority.value,
            "preferred_model": task_request.preferred_model,
            "parent_task_id": task_request.parent_task_id,
        }
        if task_request.context:
            context["extra"] = task_request.context

        # Run the main agent
        result = await self._main_agent.run(task_request.prompt, context)

        logger.info(
            "Task completed: %s (status: %s, duration: %dms)",
            task_request.id,
            result.status.value,
            result.duration_ms,
        )

        return result

    async def _send_status(self, status: str) -> None:
        """Send a status update to the Rust core.

        Args:
            status: The status string (e.g., "online", "offline", "busy").
        """
        if not self.ipc_client.connected:
            return

        try:
            await self.ipc_client.send_notification(
                target="nexus-core",
                msg_type=MessageType.STATUS,
                payload={
                    "service": self.config.service_name,
                    "status": status,
                    "timestamp": int(time.time() * 1000),
                    "tools_available": self._tool_registry.size,
                },
            )
        except Exception as exc:
            logger.warning("Failed to send status: %s", exc)

    async def shutdown(self) -> None:
        """Gracefully shut down the AI layer service."""
        logger.info("Shutting down AI layer...")
        self._running = False

        # Send offline status
        await self._send_status("offline")

        # Disconnect IPC
        try:
            await self.ipc_client.close()
        except Exception:
            pass

        logger.info("AI layer shutdown complete")

    def request_stop(self) -> None:
        """Request a graceful stop of the service."""
        self._running = False


async def main() -> None:
    """Main entry point for the AI layer."""
    service = NexusAIService()

    # Set up signal handlers for graceful shutdown
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, service.request_stop)

    await service.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as exc:
        logger.critical("Fatal error: %s", exc, exc_info=True)
        sys.exit(1)
