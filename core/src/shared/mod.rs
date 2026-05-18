// =============================================================================
// NEXUS Core — Shared Types Re-export
// =============================================================================
// Re-exports the shared protocol types from the shared/ directory.
// In a real monorepo, this would be a path dependency. Here we inline
// the types to keep the project self-contained and compilable.

pub mod types {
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
    #[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Hash)]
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
    #[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Hash)]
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
    #[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Hash)]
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

    // =========================================================================
    // Core Message Envelope
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct NexusMessage {
        pub id: String,
        pub source: String,
        pub target: String,
        pub msg_type: MessageType,
        pub payload: HashMap<String, serde_json::Value>,
        pub timestamp: i64,
        pub correlation_id: String,
    }

    // =========================================================================
    // Task Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct TaskRequest {
        pub id: String,
        pub task_type: TaskType,
        pub prompt: String,
        pub priority: Priority,
        pub preferred_model: Option<String>,
        pub context: serde_json::Value,
        pub parent_task_id: Option<String>,
        pub timeout_ms: u64,
    }

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct TaskResult {
        pub task_id: String,
        pub status: TaskStatus,
        pub output: String,
        pub error: Option<String>,
        pub model_used: String,
        pub tokens_used: u64,
        pub duration_ms: u64,
        pub artifacts: Vec<String>,
    }

    // =========================================================================
    // Agent Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct AgentInfo {
        pub agent_id: String,
        pub agent_type: AgentType,
        pub status: AgentStatus,
        pub current_task: Option<String>,
        pub capabilities: Vec<String>,
        pub trust_score: u32,
        pub memory_usage_mb: f64,
    }

    // =========================================================================
    // Swarm Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct SwarmInfo {
        pub swarm_id: String,
        pub swarm_type: SwarmType,
        pub status: SwarmStatus,
        pub agent_count: u32,
        pub tasks_completed: u32,
        pub tasks_pending: u32,
        pub created_at: String,
    }

    // =========================================================================
    // Model Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct ModelInfo {
        pub model_id: String,
        pub provider: String,
        pub display_name: String,
        pub tier: ModelTier,
        pub strength: Vec<ModelStrength>,
        pub cost_per_1m_tokens: f64,
        pub rate_limit_per_min: u32,
        pub rate_limit_per_day: u32,
        pub window_size: u32,
        pub window_reset_hours: u32,
        pub available: bool,
        pub endpoint_type: EndpointType,
    }

    // =========================================================================
    // Vault Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct VaultEntry {
        pub id: String,
        pub service: String,
        pub key_type: KeyType,
        pub encrypted_value: String,
        pub created_at: String,
        pub last_used: String,
        pub last_verified: String,
        pub is_valid: bool,
    }

    // =========================================================================
    // Storage Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct StorageFile {
        pub id: String,
        pub filename: String,
        pub path: String,
        pub size_bytes: u64,
        pub mime_type: String,
        pub created_by: String,
        pub created_at: String,
        pub modified_at: String,
        pub tags: Vec<String>,
        pub is_deleted: bool,
    }

    // =========================================================================
    // Memory Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct MemoryFact {
        pub id: String,
        pub fact_type: FactType,
        pub content: String,
        pub confidence: f64,
        pub access_count: u32,
        pub created_at: String,
        pub last_accessed: String,
        pub source_conversation_id: String,
    }

    // =========================================================================
    // Trust Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct TrustAction {
        pub action_category: String,
        pub current_score: u32,
        pub required_approvals: u32,
        pub auto_execute: bool,
        pub total_executions: u32,
        pub successful_executions: u32,
        pub failed_executions: u32,
    }

    // =========================================================================
    // Micro Agent Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct MicroAgentConfig {
        pub id: String,
        pub name: String,
        pub agent_type: MicroAgentType,
        pub schedule: String,
        pub enabled: bool,
        pub llm_needed: bool,
        pub memory_limit_mb: u32,
        pub last_run: String,
        pub next_run: String,
        pub run_count: u32,
        pub error_count: u32,
    }

    // =========================================================================
    // Free Tier Status Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct FreeTierStatus {
        pub model_id: String,
        pub tier: ModelTier,
        pub used_this_period: u32,
        pub limit_this_period: u32,
        pub resets_at: String,
        pub is_available: bool,
    }

    // =========================================================================
    // API Key Detection Types
    // =========================================================================

    #[derive(Debug, Clone, Serialize, Deserialize)]
    #[serde(rename_all = "camelCase")]
    pub struct APIKeyDetection {
        pub detected_service: String,
        pub key_pattern: String,
        pub confidence: f64,
        pub needs_context: bool,
    }
}
