// =============================================================================
// NEXUS Shared Protocol Types — Rust
// =============================================================================
// Mirror of shared/types.ts. All types use serde for JSON serialization.
// Field names are snake_case in Rust, serialized as camelCase via serde rename.
// Enums serialize as lowercase snake_case strings to match the TypeScript source.
// =============================================================================

use serde::{Deserialize, Serialize};
use std::collections::HashMap;

// ---------------------------------------------------------------------------
// Message Type Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MessageType {
    Task,
    Result,
    Error,
    Status,
    Heartbeat,
    Command,
    Query,
}

// ---------------------------------------------------------------------------
// Task Type Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TaskType {
    Code,
    Research,
    Analysis,
    Creative,
    Scraping,
    Monitoring,
    ToolCreation,
    SkillCreation,
    General,
}

// ---------------------------------------------------------------------------
// Priority Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Priority {
    Low,
    Medium,
    High,
    Critical,
}

// ---------------------------------------------------------------------------
// Task Status Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TaskStatus {
    Success,
    Partial,
    Failed,
    Queued,
    Running,
}

// ---------------------------------------------------------------------------
// Agent Type Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AgentType {
    Main,
    Supervisor,
    Coder,
    Developer,
    CloudOps,
    McpManager,
    ToolSmith,
    SkillSmith,
    DataAnalyst,
    SecurityGuard,
    Sandbox,
    Micro,
}

// ---------------------------------------------------------------------------
// Agent Status Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AgentStatus {
    Idle,
    Working,
    Failed,
    Offline,
}

// ---------------------------------------------------------------------------
// Swarm Type Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SwarmType {
    Research,
    Scraping,
    Analysis,
    Custom,
}

// ---------------------------------------------------------------------------
// Swarm Status Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SwarmStatus {
    Idle,
    Active,
    Completed,
    Failed,
}

// ---------------------------------------------------------------------------
// Model Tier Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ModelTier {
    FreeUnlimited,
    FreeWindowed,
    FreeCredit,
    Paid,
}

// ---------------------------------------------------------------------------
// Model Strength Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ModelStrength {
    Code,
    Reasoning,
    Creative,
    Analysis,
    Fast,
    General,
}

// ---------------------------------------------------------------------------
// Endpoint Type Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EndpointType {
    Api,
    WebInterface,
}

// ---------------------------------------------------------------------------
// Key Type Enum (Vault)
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum KeyType {
    ApiKey,
    OauthToken,
    SshKey,
    Password,
}

// ---------------------------------------------------------------------------
// Fact Type Enum (Memory)
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FactType {
    Preference,
    Pattern,
    Relationship,
    Context,
    Skill,
}

// ---------------------------------------------------------------------------
// Micro Agent Type Enum
// ---------------------------------------------------------------------------
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MicroAgentType {
    DailyBriefing,
    HealthMonitor,
    CronRunner,
    ScriptWriter,
    WorkflowEngine,
    LogWatcher,
    CostTracker,
    BackupManager,
    SecurityScanner,
    EmailProcessor,
    SyncAgent,
    MetricCollector,
    UpdateChecker,
    MemoryPruner,
    Custom,
}

// =============================================================================
// Core Message Envelope
// =============================================================================

/// NexusMessage is the universal envelope for all inter-service communication.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct NexusMessage {
    /// Unique message identifier (UUID v4)
    pub id: String,
    /// Service name that sent this message
    pub source: String,
    /// Target service name
    pub target: String,
    /// Type of message — determines how the payload is interpreted
    pub msg_type: MessageType,
    /// JSON-serializable payload
    pub payload: HashMap<String, serde_json::Value>,
    /// Unix timestamp (milliseconds) when message was created
    pub timestamp: i64,
    /// Correlates request/response pairs
    pub correlation_id: String,
}

// =============================================================================
// Task Types
// =============================================================================

/// TaskRequest represents a unit of work to be processed by an agent or swarm.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TaskRequest {
    /// Unique task identifier (UUID v4)
    pub id: String,
    /// Category of task
    pub task_type: TaskType,
    /// The natural-language prompt
    pub prompt: String,
    /// Urgency level
    pub priority: Priority,
    /// Preferred LLM model to use
    pub preferred_model: Option<String>,
    /// Additional context data
    pub context: serde_json::Value,
    /// Parent task ID for hierarchical decomposition
    pub parent_task_id: Option<String>,
    /// Maximum execution time in milliseconds
    pub timeout_ms: u64,
}

/// TaskResult is returned after a task completes or fails.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TaskResult {
    /// The task ID this result belongs to
    pub task_id: String,
    /// Final status of the task
    pub status: TaskStatus,
    /// The primary output of the task
    pub output: String,
    /// Error message if status is failed or partial
    pub error: Option<String>,
    /// The model that was actually used
    pub model_used: String,
    /// Total tokens consumed
    pub tokens_used: u64,
    /// Wall-clock execution time in milliseconds
    pub duration_ms: u64,
    /// File paths created or modified
    pub artifacts: Vec<String>,
}

// =============================================================================
// Agent Types
// =============================================================================

/// AgentInfo describes a single agent instance.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct AgentInfo {
    /// Unique agent identifier
    pub agent_id: String,
    /// What kind of agent this is
    pub agent_type: AgentType,
    /// Current operational status
    pub status: AgentStatus,
    /// Current task ID, if any
    pub current_task: Option<String>,
    /// List of capability strings
    pub capabilities: Vec<String>,
    /// Trust score 0–100
    pub trust_score: u32,
    /// Current memory usage in MB
    pub memory_usage_mb: f64,
}

// =============================================================================
// Swarm Types
// =============================================================================

/// SwarmInfo describes a coordinated group of agents.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SwarmInfo {
    /// Unique swarm identifier
    pub swarm_id: String,
    /// What kind of work this swarm does
    pub swarm_type: SwarmType,
    /// Current swarm status
    pub status: SwarmStatus,
    /// Number of agents in the swarm
    pub agent_count: u32,
    /// Total tasks completed
    pub tasks_completed: u32,
    /// Tasks waiting to be assigned
    pub tasks_pending: u32,
    /// ISO 8601 timestamp when created
    pub created_at: String,
}

// =============================================================================
// Model Types
// =============================================================================

/// ModelInfo describes an LLM model available to the system.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ModelInfo {
    /// Unique model identifier
    pub model_id: String,
    /// Provider name
    pub provider: String,
    /// Human-readable display name
    pub display_name: String,
    /// Pricing/access tier
    pub tier: ModelTier,
    /// What this model is good at
    pub strength: Vec<ModelStrength>,
    /// Cost per 1M tokens in USD
    pub cost_per_1m_tokens: f64,
    /// Maximum requests per minute
    pub rate_limit_per_min: u32,
    /// Maximum requests per day
    pub rate_limit_per_day: u32,
    /// Window size for rate-limited tiers
    pub window_size: u32,
    /// Hours before window resets
    pub window_reset_hours: u32,
    /// Whether the model is reachable and usable
    pub available: bool,
    /// How we interact with this model
    pub endpoint_type: EndpointType,
}

// =============================================================================
// Vault Types
// =============================================================================

/// VaultEntry stores an encrypted credential.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct VaultEntry {
    /// Unique entry identifier
    pub id: String,
    /// Service name
    pub service: String,
    /// Credential type
    pub key_type: KeyType,
    /// Encrypted credential value
    pub encrypted_value: String,
    /// ISO 8601 creation timestamp
    pub created_at: String,
    /// ISO 8601 last-used timestamp
    pub last_used: String,
    /// ISO 8601 last-verified timestamp
    pub last_verified: String,
    /// Whether the credential passed verification
    pub is_valid: bool,
}

// =============================================================================
// Storage Types
// =============================================================================

/// StorageFile represents a file in the shared storage system.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct StorageFile {
    /// Unique file identifier
    pub id: String,
    /// Original filename
    pub filename: String,
    /// Full path within the storage volume
    pub path: String,
    /// File size in bytes
    pub size_bytes: u64,
    /// MIME type
    pub mime_type: String,
    /// Agent ID or "user" that created this file
    pub created_by: String,
    /// ISO 8601 creation timestamp
    pub created_at: String,
    /// ISO 8601 last-modified timestamp
    pub modified_at: String,
    /// User-defined tags
    pub tags: Vec<String>,
    /// Soft-delete flag
    pub is_deleted: bool,
}

// =============================================================================
// Memory Types
// =============================================================================

/// MemoryFact represents a piece of knowledge the system has learned.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MemoryFact {
    /// Unique fact identifier
    pub id: String,
    /// Category of this fact
    pub fact_type: FactType,
    /// The actual fact content
    pub content: String,
    /// Confidence score 0.0–1.0
    pub confidence: f64,
    /// How many times this fact has been referenced
    pub access_count: u32,
    /// ISO 8601 creation timestamp
    pub created_at: String,
    /// ISO 8601 last-accessed timestamp
    pub last_accessed: String,
    /// Conversation ID where this fact was learned
    pub source_conversation_id: String,
}

// =============================================================================
// Trust Types
// =============================================================================

/// TrustAction defines the trust policy for a category of actions.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TrustAction {
    /// Category of action
    pub action_category: String,
    /// Current trust score 0–100
    pub current_score: u32,
    /// Approvals required before auto-execution
    pub required_approvals: u32,
    /// Whether the action can execute without confirmation
    pub auto_execute: bool,
    /// Total execution attempts
    pub total_executions: u32,
    /// Successful executions
    pub successful_executions: u32,
    /// Failed executions
    pub failed_executions: u32,
}

// =============================================================================
// Micro Agent Types
// =============================================================================

/// MicroAgentConfig defines a background micro-agent with optional scheduling.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MicroAgentConfig {
    /// Unique micro-agent identifier
    pub id: String,
    /// Human-readable name
    pub name: String,
    /// What kind of micro-agent this is
    pub agent_type: MicroAgentType,
    /// Cron expression for scheduling
    pub schedule: String,
    /// Whether the micro-agent is active
    pub enabled: bool,
    /// Whether LLM access is needed
    pub llm_needed: bool,
    /// Maximum memory in MB
    pub memory_limit_mb: u32,
    /// ISO 8601 timestamp of last execution
    pub last_run: String,
    /// ISO 8601 timestamp of next scheduled execution
    pub next_run: String,
    /// Total number of runs
    pub run_count: u32,
    /// Total errors encountered
    pub error_count: u32,
}

// =============================================================================
// Free Tier Status Types
// =============================================================================

/// FreeTierStatus tracks usage of a free-tier model's rate window.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct FreeTierStatus {
    /// The model this status refers to
    pub model_id: String,
    /// The tier type
    pub tier: ModelTier,
    /// Requests used in the current period
    pub used_this_period: u32,
    /// Maximum requests in the current period
    pub limit_this_period: u32,
    /// ISO 8601 timestamp when the period resets
    pub resets_at: String,
    /// Whether a new request can be made right now
    pub is_available: bool,
}

// =============================================================================
// API Key Detection Types
// =============================================================================

/// APIKeyDetection represents a discovered API key or credential.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct APIKeyDetection {
    /// The service the key belongs to
    pub detected_service: String,
    /// The regex pattern that matched the key
    pub key_pattern: String,
    /// Confidence that this is a real key (0.0–1.0)
    pub confidence: f64,
    /// Whether surrounding context is needed to confirm
    pub needs_context: bool,
}
