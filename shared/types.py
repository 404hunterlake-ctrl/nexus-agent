"""
NEXUS Shared Protocol Types — Python (Pydantic)
================================================================================
Mirror of shared/types.ts. All types use Pydantic BaseModel with camelCase
aliases for JSON serialization compatibility with the other language runtimes.
Enums use Python Enum with string values matching the TypeScript source.
================================================================================
"""

from __future__ import annotations

from enum import Enum
from typing import Any, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Message Type Enum
# ---------------------------------------------------------------------------
class MessageType(str, Enum):
    TASK = "task"
    RESULT = "result"
    ERROR = "error"
    STATUS = "status"
    HEARTBEAT = "heartbeat"
    COMMAND = "command"
    QUERY = "query"


# ---------------------------------------------------------------------------
# Task Type Enum
# ---------------------------------------------------------------------------
class TaskType(str, Enum):
    CODE = "code"
    RESEARCH = "research"
    ANALYSIS = "analysis"
    CREATIVE = "creative"
    SCRAPING = "scraping"
    MONITORING = "monitoring"
    TOOL_CREATION = "tool_creation"
    SKILL_CREATION = "skill_creation"
    GENERAL = "general"


# ---------------------------------------------------------------------------
# Priority Enum
# ---------------------------------------------------------------------------
class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ---------------------------------------------------------------------------
# Task Status Enum
# ---------------------------------------------------------------------------
class TaskStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    QUEUED = "queued"
    RUNNING = "running"


# ---------------------------------------------------------------------------
# Agent Type Enum
# ---------------------------------------------------------------------------
class AgentType(str, Enum):
    MAIN = "main"
    SUPERVISOR = "supervisor"
    CODER = "coder"
    DEVELOPER = "developer"
    CLOUD_OPS = "cloud_ops"
    MCP_MANAGER = "mcp_manager"
    TOOL_SMITH = "tool_smith"
    SKILL_SMITH = "skill_smith"
    DATA_ANALYST = "data_analyst"
    SECURITY_GUARD = "security_guard"
    SANDBOX = "sandbox"
    MICRO = "micro"


# ---------------------------------------------------------------------------
# Agent Status Enum
# ---------------------------------------------------------------------------
class AgentStatus(str, Enum):
    IDLE = "idle"
    WORKING = "working"
    FAILED = "failed"
    OFFLINE = "offline"


# ---------------------------------------------------------------------------
# Swarm Type Enum
# ---------------------------------------------------------------------------
class SwarmType(str, Enum):
    RESEARCH = "research"
    SCRAPING = "scraping"
    ANALYSIS = "analysis"
    CUSTOM = "custom"


# ---------------------------------------------------------------------------
# Swarm Status Enum
# ---------------------------------------------------------------------------
class SwarmStatus(str, Enum):
    IDLE = "idle"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Model Tier Enum
# ---------------------------------------------------------------------------
class ModelTier(str, Enum):
    FREE_UNLIMITED = "free_unlimited"
    FREE_WINDOWED = "free_windowed"
    FREE_CREDIT = "free_credit"
    PAID = "paid"


# ---------------------------------------------------------------------------
# Model Strength Enum
# ---------------------------------------------------------------------------
class ModelStrength(str, Enum):
    CODE = "code"
    REASONING = "reasoning"
    CREATIVE = "creative"
    ANALYSIS = "analysis"
    FAST = "fast"
    GENERAL = "general"


# ---------------------------------------------------------------------------
# Endpoint Type Enum
# ---------------------------------------------------------------------------
class EndpointType(str, Enum):
    API = "api"
    WEB_INTERFACE = "web_interface"


# ---------------------------------------------------------------------------
# Key Type Enum (Vault)
# ---------------------------------------------------------------------------
class KeyType(str, Enum):
    API_KEY = "api_key"
    OAUTH_TOKEN = "oauth_token"
    SSH_KEY = "ssh_key"
    PASSWORD = "password"


# ---------------------------------------------------------------------------
# Fact Type Enum (Memory)
# ---------------------------------------------------------------------------
class FactType(str, Enum):
    PREFERENCE = "preference"
    PATTERN = "pattern"
    RELATIONSHIP = "relationship"
    CONTEXT = "context"
    SKILL = "skill"


# ---------------------------------------------------------------------------
# Micro Agent Type Enum
# ---------------------------------------------------------------------------
class MicroAgentType(str, Enum):
    DAILY_BRIEFING = "daily_briefing"
    HEALTH_MONITOR = "health_monitor"
    CRON_RUNNER = "cron_runner"
    SCRIPT_WRITER = "script_writer"
    WORKFLOW_ENGINE = "workflow_engine"
    LOG_WATCHER = "log_watcher"
    COST_TRACKER = "cost_tracker"
    BACKUP_MANAGER = "backup_manager"
    SECURITY_SCANNER = "security_scanner"
    EMAIL_PROCESSOR = "email_processor"
    SYNC_AGENT = "sync_agent"
    METRIC_COLLECTOR = "metric_collector"
    UPDATE_CHECKER = "update_checker"
    MEMORY_PRUNER = "memory_pruner"
    CUSTOM = "custom"


# =============================================================================
# Core Message Envelope
# =============================================================================


class NexusMessage(BaseModel):
    """Universal envelope for all inter-service communication."""

    id: str = Field(..., alias="id", description="Unique message identifier (UUID v4)")
    source: str = Field(..., alias="source", description="Service name that sent this message")
    target: str = Field(..., alias="target", description="Target service name")
    msg_type: MessageType = Field(..., alias="msgType", description="Type of message")
    payload: dict[str, Any] = Field(
        default_factory=dict, alias="payload", description="JSON-serializable payload"
    )
    timestamp: int = Field(
        ..., alias="timestamp", description="Unix timestamp (ms) when message was created"
    )
    correlation_id: str = Field(
        ..., alias="correlationId", description="Correlates request/response pairs"
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# Task Types
# =============================================================================


class TaskRequest(BaseModel):
    """Represents a unit of work to be processed by an agent or swarm."""

    id: str = Field(..., alias="id", description="Unique task identifier (UUID v4)")
    task_type: TaskType = Field(..., alias="taskType", description="Category of task")
    prompt: str = Field(..., alias="prompt", description="Natural-language prompt")
    priority: Priority = Field(..., alias="priority", description="Urgency level")
    preferred_model: Optional[str] = Field(
        None, alias="preferredModel", description="Preferred LLM model to use"
    )
    context: Any = Field(None, alias="context", description="Additional context data")
    parent_task_id: Optional[str] = Field(
        None, alias="parentTaskId", description="Parent task ID for hierarchical decomposition"
    )
    timeout_ms: int = Field(..., alias="timeoutMs", description="Maximum execution time in ms")

    model_config = {"populate_by_name": True}


class TaskResult(BaseModel):
    """Returned after a task completes or fails."""

    task_id: str = Field(..., alias="taskId", description="The task ID this result belongs to")
    status: TaskStatus = Field(..., alias="status", description="Final status of the task")
    output: str = Field(..., alias="output", description="The primary output of the task")
    error: Optional[str] = Field(
        None, alias="error", description="Error message if status is failed or partial"
    )
    model_used: str = Field(..., alias="modelUsed", description="The model that was actually used")
    tokens_used: int = Field(..., alias="tokensUsed", description="Total tokens consumed")
    duration_ms: int = Field(
        ..., alias="durationMs", description="Wall-clock execution time in ms"
    )
    artifacts: List[str] = Field(
        default_factory=list, alias="artifacts", description="File paths created or modified"
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# Agent Types
# =============================================================================


class AgentInfo(BaseModel):
    """Describes a single agent instance in the system."""

    agent_id: str = Field(..., alias="agentId", description="Unique agent identifier")
    agent_type: AgentType = Field(..., alias="agentType", description="What kind of agent this is")
    status: AgentStatus = Field(..., alias="status", description="Current operational status")
    current_task: Optional[str] = Field(
        None, alias="currentTask", description="Current task ID, if any"
    )
    capabilities: List[str] = Field(
        default_factory=list, alias="capabilities", description="List of capability strings"
    )
    trust_score: int = Field(
        ..., alias="trustScore", description="Trust score 0-100", ge=0, le=100
    )
    memory_usage_mb: float = Field(
        ..., alias="memoryUsageMb", description="Current memory usage in MB", ge=0
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# Swarm Types
# =============================================================================


class SwarmInfo(BaseModel):
    """Describes a coordinated group of agents."""

    swarm_id: str = Field(..., alias="swarmId", description="Unique swarm identifier")
    swarm_type: SwarmType = Field(..., alias="swarmType", description="What kind of work this swarm does")
    status: SwarmStatus = Field(..., alias="status", description="Current swarm status")
    agent_count: int = Field(..., alias="agentCount", description="Number of agents in the swarm", ge=0)
    tasks_completed: int = Field(..., alias="tasksCompleted", description="Total tasks completed", ge=0)
    tasks_pending: int = Field(..., alias="tasksPending", description="Tasks waiting to be assigned", ge=0)
    created_at: str = Field(..., alias="createdAt", description="ISO 8601 creation timestamp")

    model_config = {"populate_by_name": True}


# =============================================================================
# Model Types
# =============================================================================


class ModelInfo(BaseModel):
    """Describes an LLM model available to the system."""

    model_id: str = Field(..., alias="modelId", description="Unique model identifier")
    provider: str = Field(..., alias="provider", description="Provider name")
    display_name: str = Field(..., alias="displayName", description="Human-readable display name")
    tier: ModelTier = Field(..., alias="tier", description="Pricing/access tier")
    strength: List[ModelStrength] = Field(
        default_factory=list, alias="strength", description="What this model is good at"
    )
    cost_per_1m_tokens: float = Field(
        ..., alias="costPer1mTokens", description="Cost per 1M tokens in USD", ge=0
    )
    rate_limit_per_min: int = Field(
        ..., alias="rateLimitPerMin", description="Maximum requests per minute", ge=0
    )
    rate_limit_per_day: int = Field(
        ..., alias="rateLimitPerDay", description="Maximum requests per day", ge=0
    )
    window_size: int = Field(
        ..., alias="windowSize", description="Window size for rate-limited tiers", ge=0
    )
    window_reset_hours: int = Field(
        ..., alias="windowResetHours", description="Hours before window resets", ge=0
    )
    available: bool = Field(..., alias="available", description="Whether the model is reachable")
    endpoint_type: EndpointType = Field(
        ..., alias="endpointType", description="How we interact with this model"
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# Vault Types
# =============================================================================


class VaultEntry(BaseModel):
    """Stores an encrypted credential."""

    id: str = Field(..., alias="id", description="Unique entry identifier")
    service: str = Field(..., alias="service", description="Service name")
    key_type: KeyType = Field(..., alias="keyType", description="Credential type")
    encrypted_value: str = Field(..., alias="encryptedValue", description="Encrypted credential value")
    created_at: str = Field(..., alias="createdAt", description="ISO 8601 creation timestamp")
    last_used: str = Field(..., alias="lastUsed", description="ISO 8601 last-used timestamp")
    last_verified: str = Field(..., alias="lastVerified", description="ISO 8601 last-verified timestamp")
    is_valid: bool = Field(..., alias="isValid", description="Whether the credential passed verification")

    model_config = {"populate_by_name": True}


# =============================================================================
# Storage Types
# =============================================================================


class StorageFile(BaseModel):
    """Represents a file in the shared storage system."""

    id: str = Field(..., alias="id", description="Unique file identifier")
    filename: str = Field(..., alias="filename", description="Original filename")
    path: str = Field(..., alias="path", description="Full path within the storage volume")
    size_bytes: int = Field(..., alias="sizeBytes", description="File size in bytes", ge=0)
    mime_type: str = Field(..., alias="mimeType", description="MIME type of the file")
    created_by: str = Field(..., alias="createdBy", description="Agent ID or 'user' that created this file")
    created_at: str = Field(..., alias="createdAt", description="ISO 8601 creation timestamp")
    modified_at: str = Field(..., alias="modifiedAt", description="ISO 8601 last-modified timestamp")
    tags: List[str] = Field(default_factory=list, alias="tags", description="User-defined tags")
    is_deleted: bool = Field(..., alias="isDeleted", description="Soft-delete flag")

    model_config = {"populate_by_name": True}


# =============================================================================
# Memory Types
# =============================================================================


class MemoryFact(BaseModel):
    """Represents a piece of knowledge the system has learned."""

    id: str = Field(..., alias="id", description="Unique fact identifier")
    fact_type: FactType = Field(..., alias="factType", description="Category of this fact")
    content: str = Field(..., alias="content", description="The actual fact content")
    confidence: float = Field(
        ..., alias="confidence", description="Confidence score 0.0-1.0", ge=0.0, le=1.0
    )
    access_count: int = Field(..., alias="accessCount", description="Times this fact has been referenced", ge=0)
    created_at: str = Field(..., alias="createdAt", description="ISO 8601 creation timestamp")
    last_accessed: str = Field(..., alias="lastAccessed", description="ISO 8601 last-accessed timestamp")
    source_conversation_id: str = Field(
        ..., alias="sourceConversationId", description="Conversation ID where this fact was learned"
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# Trust Types
# =============================================================================


class TrustAction(BaseModel):
    """Defines the trust policy for a category of actions."""

    action_category: str = Field(..., alias="actionCategory", description="Category of action")
    current_score: int = Field(
        ..., alias="currentScore", description="Current trust score 0-100", ge=0, le=100
    )
    required_approvals: int = Field(
        ..., alias="requiredApprovals", description="Approvals required before auto-execution", ge=0
    )
    auto_execute: bool = Field(
        ..., alias="autoExecute", description="Whether the action can execute without confirmation"
    )
    total_executions: int = Field(
        ..., alias="totalExecutions", description="Total execution attempts", ge=0
    )
    successful_executions: int = Field(
        ..., alias="successfulExecutions", description="Successful executions", ge=0
    )
    failed_executions: int = Field(
        ..., alias="failedExecutions", description="Failed executions", ge=0
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# Micro Agent Types
# =============================================================================


class MicroAgentConfig(BaseModel):
    """Defines a background micro-agent with optional scheduling."""

    id: str = Field(..., alias="id", description="Unique micro-agent identifier")
    name: str = Field(..., alias="name", description="Human-readable name")
    agent_type: MicroAgentType = Field(..., alias="agentType", description="What kind of micro-agent this is")
    schedule: str = Field(..., alias="schedule", description="Cron expression for scheduling")
    enabled: bool = Field(..., alias="enabled", description="Whether the micro-agent is active")
    llm_needed: bool = Field(..., alias="llmNeeded", description="Whether LLM access is needed")
    memory_limit_mb: int = Field(
        ..., alias="memoryLimitMb", description="Maximum memory in MB", ge=0
    )
    last_run: str = Field(..., alias="lastRun", description="ISO 8601 timestamp of last execution")
    next_run: str = Field(..., alias="nextRun", description="ISO 8601 timestamp of next scheduled execution")
    run_count: int = Field(..., alias="runCount", description="Total number of runs", ge=0)
    error_count: int = Field(..., alias="errorCount", description="Total errors encountered", ge=0)

    model_config = {"populate_by_name": True}


# =============================================================================
# Free Tier Status Types
# =============================================================================


class FreeTierStatus(BaseModel):
    """Tracks usage of a free-tier model's rate window."""

    model_id: str = Field(..., alias="modelId", description="The model this status refers to")
    tier: ModelTier = Field(..., alias="tier", description="The tier type")
    used_this_period: int = Field(
        ..., alias="usedThisPeriod", description="Requests used in current period", ge=0
    )
    limit_this_period: int = Field(
        ..., alias="limitThisPeriod", description="Maximum requests in current period", ge=0
    )
    resets_at: str = Field(..., alias="resetsAt", description="ISO 8601 timestamp when period resets")
    is_available: bool = Field(
        ..., alias="isAvailable", description="Whether a new request can be made right now"
    )

    model_config = {"populate_by_name": True}


# =============================================================================
# API Key Detection Types
# =============================================================================


class APIKeyDetection(BaseModel):
    """Represents a discovered API key or credential in a codebase."""

    detected_service: str = Field(
        ..., alias="detectedService", description="The service the key belongs to"
    )
    key_pattern: str = Field(
        ..., alias="keyPattern", description="The regex pattern that matched the key"
    )
    confidence: float = Field(
        ..., alias="confidence", description="Confidence that this is a real key (0.0-1.0)", ge=0.0, le=1.0
    )
    needs_context: bool = Field(
        ..., alias="needsContext", description="Whether surrounding context is needed to confirm"
    )

    model_config = {"populate_by_name": True}
