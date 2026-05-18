// ============================================================================
// NEXUS Multi-AI Agent Platform — Frontend Types
// ============================================================================

// --- Agent Types ---
export type AgentStatus = "idle" | "working" | "failed" | "offline";
export type AgentType = "orchestrator" | "coder" | "researcher" | "writer" | "analyst" | "reviewer" | "custom";

export interface Agent {
  id: string;
  name: string;
  type: AgentType;
  status: AgentStatus;
  currentTask?: string;
  trustScore: number;
  trustBreakdown: TrustBreakdown;
  lastActive: string;
  model?: string;
  description: string;
}

export interface TrustBreakdown {
  codeGeneration: number;
  codeReview: number;
  fileAccess: number;
  networkAccess: number;
  dataHandling: number;
}

// --- Chat Types ---
export type MessageRole = "user" | "agent" | "system";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  agentId?: string;
  agentName?: string;
  model?: string;
  timestamp: string;
  attachments?: FileAttachment[];
  isStreaming?: boolean;
}

export interface FileAttachment {
  id: string;
  name: string;
  type: string;
  size: number;
  url: string;
}

export interface ChatSession {
  id: string;
  title: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
}

// --- Swarm Types ---
export interface Swarm {
  id: string;
  name: string;
  status: "active" | "idle" | "completed" | "failed";
  taskCount: number;
  completedTasks: number;
  agents: string[];
  createdAt: string;
}

// --- Model Types ---
export type ModelStatus = "available" | "rate_limited" | "offline" | "busy";

export interface AIModel {
  id: string;
  name: string;
  provider: string;
  status: ModelStatus;
  freeTierWindow?: FreeTierWindow;
  rateLimit: RateLimitInfo;
  costPerToken: number;
  totalUsage: number;
  capabilities: string[];
}

export interface FreeTierWindow {
  startHour: number;
  endHour: number;
  timezone: string;
  maxRequests: number;
  usedRequests: number;
}

export interface RateLimitInfo {
  requestsPerMinute: number;
  tokensPerMinute: number;
  currentRpm: number;
  currentTpm: number;
}

export interface RoutingRule {
  id: string;
  taskType: string;
  preferredModel: string;
  fallbackModel: string;
  priority: number;
}

// --- Storage Types ---
export interface StorageFile {
  id: string;
  name: string;
  type: "file" | "folder";
  mimeType?: string;
  size: number;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
  path: string;
  parentId?: string;
}

// --- Vault Types ---
export interface APIKey {
  id: string;
  service: string;
  keyPreview: string;
  lastFour: string;
  isValid?: boolean;
  verifiedAt?: string;
  createdAt: string;
  confidence: number;
}

export interface KeyDetection {
  service: string;
  confidence: number;
  keyPreview: string;
  startIndex: number;
  endIndex: number;
}

// --- Micro Agent Types ---
export type MicroAgentStatus = "running" | "stopped" | "error";
export type MicroAgentSchedule = "cron" | "interval" | "webhook" | "manual";

export interface MicroAgent {
  id: string;
  name: string;
  description: string;
  status: MicroAgentStatus;
  enabled: boolean;
  schedule: MicroAgentSchedule;
  scheduleValue: string;
  lastRun?: string;
  nextRun?: string;
  runCount: number;
  errorCount: number;
  lastError?: string;
}

export interface MicroAgentRun {
  id: string;
  agentId: string;
  startedAt: string;
  completedAt?: string;
  status: "success" | "failed" | "running";
  duration?: number;
  result?: string;
  error?: string;
}

// --- Dashboard Types ---
export interface SystemStats {
  totalAgents: number;
  activeAgents: number;
  totalTasks: number;
  completedTasks: number;
  failedTasks: number;
  memoryUsage: MemoryStats;
  uptime: number;
}

export interface MemoryStats {
  shortTerm: number;
  working: number;
  longTerm: number;
  total: number;
  limit: number;
}

export interface TaskHistory {
  id: string;
  type: string;
  agent: string;
  model: string;
  status: "completed" | "failed" | "running";
  duration: number;
  cost: number;
  timestamp: string;
}

export interface CostEntry {
  model: string;
  tokens: number;
  cost: number;
  date: string;
}

// --- WebSocket Types ---
export type WSEventType =
  | "chat_message"
  | "task_status"
  | "agent_status"
  | "swarm_activity"
  | "model_window_reset"
  | "system_stats";

export interface WSEvent {
  type: WSEventType;
  payload: unknown;
  timestamp: string;
}

// --- Navigation Types ---
export type NavPage =
  | "dashboard"
  | "chat"
  | "storage"
  | "vault"
  | "models"
  | "agents"
  | "micro";
