// =============================================================================
// NEXUS Shared Protocol Types — TypeScript (Source of Truth)
// =============================================================================
// These types define the universal message protocol between all NEXUS services:
//   - Rust Core (orchestration, routing, persistence)
//   - Go Swarms (concurrent agent clusters)
//   - Python AI Layer (LLM inference, skill execution)
//   - Next.js Frontend (user interface, real-time updates)
//
// All communication uses JSON over Unix domain sockets (or TCP fallback).
// Field names use camelCase. All enums are string-based for JSON compatibility.
// =============================================================================

// ---------------------------------------------------------------------------
// Message Type Enum
// ---------------------------------------------------------------------------
export enum MessageType {
  Task = "task",
  Result = "result",
  Error = "error",
  Status = "status",
  Heartbeat = "heartbeat",
  Command = "command",
  Query = "query",
}

// ---------------------------------------------------------------------------
// Task Type Enum
// ---------------------------------------------------------------------------
export enum TaskType {
  Code = "code",
  Research = "research",
  Analysis = "analysis",
  Creative = "creative",
  Scraping = "scraping",
  Monitoring = "monitoring",
  ToolCreation = "tool_creation",
  SkillCreation = "skill_creation",
  General = "general",
}

// ---------------------------------------------------------------------------
// Priority Enum
// ---------------------------------------------------------------------------
export enum Priority {
  Low = "low",
  Medium = "medium",
  High = "high",
  Critical = "critical",
}

// ---------------------------------------------------------------------------
// Task Status Enum
// ---------------------------------------------------------------------------
export enum TaskStatus {
  Success = "success",
  Partial = "partial",
  Failed = "failed",
  Queued = "queued",
  Running = "running",
}

// ---------------------------------------------------------------------------
// Agent Type Enum
// ---------------------------------------------------------------------------
export enum AgentType {
  Main = "main",
  Supervisor = "supervisor",
  Coder = "coder",
  Developer = "developer",
  CloudOps = "cloud_ops",
  McpManager = "mcp_manager",
  ToolSmith = "tool_smith",
  SkillSmith = "skill_smith",
  DataAnalyst = "data_analyst",
  SecurityGuard = "security_guard",
  Sandbox = "sandbox",
  Micro = "micro",
}

// ---------------------------------------------------------------------------
// Agent Status Enum
// ---------------------------------------------------------------------------
export enum AgentStatus {
  Idle = "idle",
  Working = "working",
  Failed = "failed",
  Offline = "offline",
}

// ---------------------------------------------------------------------------
// Swarm Type Enum
// ---------------------------------------------------------------------------
export enum SwarmType {
  Research = "research",
  Scraping = "scraping",
  Analysis = "analysis",
  Custom = "custom",
}

// ---------------------------------------------------------------------------
// Swarm Status Enum
// ---------------------------------------------------------------------------
export enum SwarmStatus {
  Idle = "idle",
  Active = "active",
  Completed = "completed",
  Failed = "failed",
}

// ---------------------------------------------------------------------------
// Model Tier Enum
// ---------------------------------------------------------------------------
export enum ModelTier {
  FreeUnlimited = "free_unlimited",
  FreeWindowed = "free_windowed",
  FreeCredit = "free_credit",
  Paid = "paid",
}

// ---------------------------------------------------------------------------
// Model Strength Enum
// ---------------------------------------------------------------------------
export enum ModelStrength {
  Code = "code",
  Reasoning = "reasoning",
  Creative = "creative",
  Analysis = "analysis",
  Fast = "fast",
  General = "general",
}

// ---------------------------------------------------------------------------
// Endpoint Type Enum
// ---------------------------------------------------------------------------
export enum EndpointType {
  API = "api",
  WebInterface = "web_interface",
}

// ---------------------------------------------------------------------------
// Key Type Enum (Vault)
// ---------------------------------------------------------------------------
export enum KeyType {
  ApiKey = "api_key",
  OauthToken = "oauth_token",
  SshKey = "ssh_key",
  Password = "password",
}

// ---------------------------------------------------------------------------
// Fact Type Enum (Memory)
// ---------------------------------------------------------------------------
export enum FactType {
  Preference = "preference",
  Pattern = "pattern",
  Relationship = "relationship",
  Context = "context",
  Skill = "skill",
}

// ---------------------------------------------------------------------------
// Micro Agent Type Enum
// ---------------------------------------------------------------------------
export enum MicroAgentType {
  DailyBriefing = "daily_briefing",
  HealthMonitor = "health_monitor",
  CronRunner = "cron_runner",
  ScriptWriter = "script_writer",
  WorkflowEngine = "workflow_engine",
  LogWatcher = "log_watcher",
  CostTracker = "cost_tracker",
  BackupManager = "backup_manager",
  SecurityScanner = "security_scanner",
  EmailProcessor = "email_processor",
  SyncAgent = "sync_agent",
  MetricCollector = "metric_collector",
  UpdateChecker = "update_checker",
  MemoryPruner = "memory_pruner",
  Custom = "custom",
}

// =============================================================================
// Core Message Envelope
// =============================================================================

/**
 * NexusMessage is the universal envelope for all inter-service communication.
 * Every message sent between services is wrapped in this structure.
 */
export interface NexusMessage {
  /** Unique message identifier (UUID v4) */
  id: string;
  /** Service name that sent this message (e.g., "core", "swarm-research-1") */
  source: string;
  /** Target service name (e.g., "core", "python-ai", "swarm-scraping") */
  target: string;
  /** Type of message — determines how the payload is interpreted */
  msgType: MessageType;
  /** JSON-serializable payload — structure depends on msgType */
  payload: Record<string, unknown>;
  /** Unix timestamp (milliseconds since epoch) when message was created */
  timestamp: number;
  /** Correlates request/response pairs — matches the id of the original message */
  correlationId: string;
}

// =============================================================================
// Task Types
// =============================================================================

/**
 * TaskRequest represents a unit of work to be processed by an agent or swarm.
 */
export interface TaskRequest {
  /** Unique task identifier (UUID v4) */
  id: string;
  /** Category of task — determines which agent type handles it */
  taskType: TaskType;
  /** The natural-language prompt describing what to do */
  prompt: string;
  /** Urgency level — higher priority tasks are dequeued first */
  priority: Priority;
  /** Preferred LLM model to use (e.g., "claude-sonnet-4", "gpt-4o") */
  preferredModel?: string;
  /** Additional context data passed to the agent */
  context: unknown;
  /** Parent task ID for hierarchical task decomposition */
  parentTaskId?: string;
  /** Maximum allowed execution time in milliseconds */
  timeoutMs: number;
}

/**
 * TaskResult is returned after a task completes (or fails).
 */
export interface TaskResult {
  /** The task ID this result belongs to */
  taskId: string;
  /** Final status of the task */
  status: TaskStatus;
  /** The primary output of the task */
  output: string;
  /** Error message if status is "failed" or "partial" */
  error?: string;
  /** The model that was actually used for processing */
  modelUsed: string;
  /** Total tokens consumed (prompt + completion) */
  tokensUsed: number;
  /** Wall-clock execution time in milliseconds */
  durationMs: number;
  /** List of file paths created or modified by the task */
  artifacts: string[];
}

// =============================================================================
// Agent Types
// =============================================================================

/**
 * AgentInfo describes a single agent instance in the system.
 */
export interface AgentInfo {
  /** Unique agent identifier */
  agentId: string;
  /** What kind of agent this is */
  agentType: AgentType;
  /** Current operational status */
  status: AgentStatus;
  /** The task ID currently being worked on, if any */
  currentTask?: string;
  /** List of capability strings (e.g., "code_generation", "web_scraping") */
  capabilities: string[];
  /** Trust score 0–100 — higher means more autonomous permissions */
  trustScore: number;
  /** Current memory usage in megabytes */
  memoryUsageMb: number;
}

// =============================================================================
// Swarm Types
// =============================================================================

/**
 * SwarmInfo describes a swarm — a coordinated group of agents.
 */
export interface SwarmInfo {
  /** Unique swarm identifier */
  swarmId: string;
  /** What kind of work this swarm does */
  swarmType: SwarmType;
  /** Current swarm status */
  status: SwarmStatus;
  /** Number of agents currently in the swarm */
  agentCount: number;
  /** Total tasks completed by this swarm */
  tasksCompleted: number;
  /** Tasks waiting to be assigned to agents */
  tasksPending: number;
  /** ISO 8601 timestamp when the swarm was created */
  createdAt: string;
}

// =============================================================================
// Model Types
// =============================================================================

/**
 * ModelInfo describes an LLM model available to the system.
 */
export interface ModelInfo {
  /** Unique model identifier (e.g., "claude-sonnet-4", "gpt-4o") */
  modelId: string;
  /** Provider name (e.g., "anthropic", "openai", "google") */
  provider: string;
  /** Human-readable display name */
  displayName: string;
  /** Pricing/access tier */
  tier: ModelTier;
  /** What this model is good at */
  strength: ModelStrength[];
  /** Cost per 1 million tokens in USD */
  costPer1mTokens: number;
  /** Maximum requests per minute */
  rateLimitPerMin: number;
  /** Maximum requests per day */
  rateLimitPerDay: number;
  /** Window size for rate-limited tiers (number of requests in window) */
  windowSize: number;
  /** Hours before the rate-limit window resets */
  windowResetHours: number;
  /** Whether the model is currently reachable and usable */
  available: boolean;
  /** How we interact with this model */
  endpointType: EndpointType;
}

// =============================================================================
// Vault Types
// =============================================================================

/**
 * VaultEntry stores an encrypted credential.
 */
export interface VaultEntry {
  /** Unique entry identifier */
  id: string;
  /** Service name (e.g., "github", "aws", "openai") */
  service: string;
  /** What kind of credential this is */
  keyType: KeyType;
  /** The encrypted credential value */
  encryptedValue: string;
  /** ISO 8601 timestamp when the entry was created */
  createdAt: string;
  /** ISO 8601 timestamp of last usage */
  lastUsed: string;
  /** ISO 8601 timestamp of last verification check */
  lastVerified: string;
  /** Whether the credential passed the last verification */
  isValid: boolean;
}

// =============================================================================
// Storage Types
// =============================================================================

/**
 * StorageFile represents a file in the shared storage system.
 */
export interface StorageFile {
  /** Unique file identifier */
  id: string;
  /** Original filename */
  filename: string;
  /** Full path within the storage volume */
  path: string;
  /** File size in bytes */
  sizeBytes: number;
  /** MIME type of the file */
  mimeType: string;
  /** Agent ID that created this file, or "user" */
  createdBy: string;
  /** ISO 8601 timestamp when the file was created */
  createdAt: string;
  /** ISO 8601 timestamp when the file was last modified */
  modifiedAt: string;
  /** User-defined tags for search and categorization */
  tags: string[];
  /** Soft-delete flag */
  isDeleted: boolean;
}

// =============================================================================
// Memory Types
// =============================================================================

/**
 * MemoryFact represents a piece of knowledge the system has learned.
 */
export interface MemoryFact {
  /** Unique fact identifier */
  id: string;
  /** Category of this fact */
  factType: FactType;
  /** The actual fact content */
  content: string;
  /** Confidence score from 0.0 to 1.0 */
  confidence: number;
  /** How many times this fact has been referenced */
  accessCount: number;
  /** ISO 8601 timestamp when the fact was created */
  createdAt: string;
  /** ISO 8601 timestamp when the fact was last accessed */
  lastAccessed: string;
  /** The conversation ID where this fact was learned */
  sourceConversationId: string;
}

// =============================================================================
// Trust Types
// =============================================================================

/**
 * TrustAction defines the trust policy for a category of actions.
 */
export interface TrustAction {
  /** Category of action (e.g., "file_write", "api_call", "shell_exec") */
  actionCategory: string;
  /** Current trust score from 0 to 100 */
  currentScore: number;
  /** Number of approvals required before auto-execution is allowed */
  requiredApprovals: number;
  /** Whether this action can execute without human confirmation */
  autoExecute: boolean;
  /** Total number of times this action has been attempted */
  totalExecutions: number;
  /** Number of successful executions */
  successfulExecutions: number;
  /** Number of failed executions */
  failedExecutions: number;
}

// =============================================================================
// Micro Agent Types
// =============================================================================

/**
 * MicroAgentConfig defines a background micro-agent with optional scheduling.
 */
export interface MicroAgentConfig {
  /** Unique micro-agent identifier */
  id: string;
  /** Human-readable name */
  name: string;
  /** What kind of micro-agent this is */
  agentType: MicroAgentType;
  /** Cron expression for scheduling (e.g., "0 */6 * * *") */
  schedule: string;
  /** Whether the micro-agent is currently active */
  enabled: boolean;
  /** Whether this micro-agent needs LLM access */
  llmNeeded: boolean;
  /** Maximum memory the micro-agent may consume in MB */
  memoryLimitMb: number;
  /** ISO 8601 timestamp of the last execution */
  lastRun: string;
  /** ISO 8601 timestamp of the next scheduled execution */
  nextRun: string;
  /** Total number of times this micro-agent has run */
  runCount: number;
  /** Total number of errors encountered */
  errorCount: number;
}

// =============================================================================
// Free Tier Status Types
// =============================================================================

/**
 * FreeTierStatus tracks usage of a free-tier model's rate window.
 */
export interface FreeTierStatus {
  /** The model this status refers to */
  modelId: string;
  /** The tier type */
  tier: ModelTier;
  /** How many requests have been used in the current period */
  usedThisPeriod: number;
  /** Maximum requests allowed in the current period */
  limitThisPeriod: number;
  /** ISO 8601 timestamp when the current period resets */
  resetsAt: string;
  /** Whether the model can accept a new request right now */
  isAvailable: boolean;
}

// =============================================================================
// API Key Detection Types
// =============================================================================

/**
 * APIKeyDetection represents a discovered API key or credential in a codebase.
 */
export interface APIKeyDetection {
  /** The service the key belongs to (e.g., "openai", "aws", "github") */
  detectedService: string;
  /** The regex pattern that matched the key (e.g., "sk-[a-zA-Z0-9]{48}") */
  keyPattern: string;
  /** Confidence that this is a real key from 0.0 to 1.0 */
  confidence: number;
  /** Whether surrounding context is needed to confirm the detection */
  needsContext: boolean;
}
