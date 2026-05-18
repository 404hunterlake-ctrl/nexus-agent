// =============================================================================
// NEXUS Shared Protocol Types — Go
// =============================================================================
// Mirror of shared/types.ts. All types use json tags for camelCase serialization.
// Enums are represented as iota int constants with a String() method and
// custom MarshalJSON/UnmarshalJSON for string-based JSON compatibility.
// =============================================================================

package nexus

import (
	"encoding/json"
	"fmt"
)

// ---------------------------------------------------------------------------
// Message Type Enum
// ---------------------------------------------------------------------------
type MessageType int

const (
	MessageTypeTask       MessageType = iota
	MessageTypeResult
	MessageTypeError
	MessageTypeStatus
	MessageTypeHeartbeat
	MessageTypeCommand
	MessageTypeQuery
)

var messageTypeStrings = map[MessageType]string{
	MessageTypeTask:       "task",
	MessageTypeResult:     "result",
	MessageTypeError:      "error",
	MessageTypeStatus:     "status",
	MessageTypeHeartbeat:  "heartbeat",
	MessageTypeCommand:    "command",
	MessageTypeQuery:      "query",
}

var messageTypeFromString = map[string]MessageType{
	"task":       MessageTypeTask,
	"result":     MessageTypeResult,
	"error":      MessageTypeError,
	"status":     MessageTypeStatus,
	"heartbeat":  MessageTypeHeartbeat,
	"command":    MessageTypeCommand,
	"query":      MessageTypeQuery,
}

func (m MessageType) String() string { return messageTypeStrings[m] }

func (m MessageType) MarshalJSON() ([]byte, error) {
	return json.Marshal(m.String())
}

func (m *MessageType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := messageTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown MessageType: %s", s)
	}
	*m = v
	return nil
}

// ---------------------------------------------------------------------------
// Task Type Enum
// ---------------------------------------------------------------------------
type TaskType int

const (
	TaskTypeCode         TaskType = iota
	TaskTypeResearch
	TaskTypeAnalysis
	TaskTypeCreative
	TaskTypeScraping
	TaskTypeMonitoring
	TaskTypeToolCreation
	TaskTypeSkillCreation
	TaskTypeGeneral
)

var taskTypeStrings = map[TaskType]string{
	TaskTypeCode:         "code",
	TaskTypeResearch:     "research",
	TaskTypeAnalysis:     "analysis",
	TaskTypeCreative:     "creative",
	TaskTypeScraping:     "scraping",
	TaskTypeMonitoring:   "monitoring",
	TaskTypeToolCreation: "tool_creation",
	TaskTypeSkillCreation: "skill_creation",
	TaskTypeGeneral:      "general",
}

var taskTypeFromString = map[string]TaskType{
	"code":           TaskTypeCode,
	"research":       TaskTypeResearch,
	"analysis":       TaskTypeAnalysis,
	"creative":       TaskTypeCreative,
	"scraping":       TaskTypeScraping,
	"monitoring":     TaskTypeMonitoring,
	"tool_creation":  TaskTypeToolCreation,
	"skill_creation": TaskTypeSkillCreation,
	"general":        TaskTypeGeneral,
}

func (t TaskType) String() string { return taskTypeStrings[t] }

func (t TaskType) MarshalJSON() ([]byte, error) {
	return json.Marshal(t.String())
}

func (t *TaskType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := taskTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown TaskType: %s", s)
	}
	*t = v
	return nil
}

// ---------------------------------------------------------------------------
// Priority Enum
// ---------------------------------------------------------------------------
type Priority int

const (
	PriorityLow      Priority = iota
	PriorityMedium
	PriorityHigh
	PriorityCritical
)

var priorityStrings = map[Priority]string{
	PriorityLow:      "low",
	PriorityMedium:   "medium",
	PriorityHigh:     "high",
	PriorityCritical: "critical",
}

var priorityFromString = map[string]Priority{
	"low":      PriorityLow,
	"medium":   PriorityMedium,
	"high":     PriorityHigh,
	"critical": PriorityCritical,
}

func (p Priority) String() string { return priorityStrings[p] }

func (p Priority) MarshalJSON() ([]byte, error) {
	return json.Marshal(p.String())
}

func (p *Priority) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := priorityFromString[s]
	if !ok {
		return fmt.Errorf("unknown Priority: %s", s)
	}
	*p = v
	return nil
}

// ---------------------------------------------------------------------------
// Task Status Enum
// ---------------------------------------------------------------------------
type TaskStatus int

const (
	TaskStatusSuccess TaskStatus = iota
	TaskStatusPartial
	TaskStatusFailed
	TaskStatusQueued
	TaskStatusRunning
)

var taskStatusStrings = map[TaskStatus]string{
	TaskStatusSuccess: "success",
	TaskStatusPartial: "partial",
	TaskStatusFailed:  "failed",
	TaskStatusQueued:  "queued",
	TaskStatusRunning: "running",
}

var taskStatusFromString = map[string]TaskStatus{
	"success": TaskStatusSuccess,
	"partial": TaskStatusPartial,
	"failed":  TaskStatusFailed,
	"queued":  TaskStatusQueued,
	"running": TaskStatusRunning,
}

func (s TaskStatus) String() string { return taskStatusStrings[s] }

func (s TaskStatus) MarshalJSON() ([]byte, error) {
	return json.Marshal(s.String())
}

func (s *TaskStatus) UnmarshalJSON(data []byte) error {
	var str string
	if err := json.Unmarshal(data, &str); err != nil {
		return err
	}
	v, ok := taskStatusFromString[str]
	if !ok {
		return fmt.Errorf("unknown TaskStatus: %s", str)
	}
	*s = v
	return nil
}

// ---------------------------------------------------------------------------
// Agent Type Enum
// ---------------------------------------------------------------------------
type AgentType int

const (
	AgentTypeMain          AgentType = iota
	AgentTypeSupervisor
	AgentTypeCoder
	AgentTypeDeveloper
	AgentTypeCloudOps
	AgentTypeMcpManager
	AgentTypeToolSmith
	AgentTypeSkillSmith
	AgentTypeDataAnalyst
	AgentTypeSecurityGuard
	AgentTypeSandbox
	AgentTypeMicro
)

var agentTypeStrings = map[AgentType]string{
	AgentTypeMain:          "main",
	AgentTypeSupervisor:    "supervisor",
	AgentTypeCoder:         "coder",
	AgentTypeDeveloper:     "developer",
	AgentTypeCloudOps:      "cloud_ops",
	AgentTypeMcpManager:    "mcp_manager",
	AgentTypeToolSmith:     "tool_smith",
	AgentTypeSkillSmith:    "skill_smith",
	AgentTypeDataAnalyst:   "data_analyst",
	AgentTypeSecurityGuard: "security_guard",
	AgentTypeSandbox:       "sandbox",
	AgentTypeMicro:         "micro",
}

var agentTypeFromString = map[string]AgentType{
	"main":           AgentTypeMain,
	"supervisor":     AgentTypeSupervisor,
	"coder":          AgentTypeCoder,
	"developer":      AgentTypeDeveloper,
	"cloud_ops":      AgentTypeCloudOps,
	"mcp_manager":    AgentTypeMcpManager,
	"tool_smith":     AgentTypeToolSmith,
	"skill_smith":    AgentTypeSkillSmith,
	"data_analyst":   AgentTypeDataAnalyst,
	"security_guard": AgentTypeSecurityGuard,
	"sandbox":        AgentTypeSandbox,
	"micro":          AgentTypeMicro,
}

func (a AgentType) String() string { return agentTypeStrings[a] }

func (a AgentType) MarshalJSON() ([]byte, error) {
	return json.Marshal(a.String())
}

func (a *AgentType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := agentTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown AgentType: %s", s)
	}
	*a = v
	return nil
}

// ---------------------------------------------------------------------------
// Agent Status Enum
// ---------------------------------------------------------------------------
type AgentStatus int

const (
	AgentStatusIdle    AgentStatus = iota
	AgentStatusWorking
	AgentStatusFailed
	AgentStatusOffline
)

var agentStatusStrings = map[AgentStatus]string{
	AgentStatusIdle:    "idle",
	AgentStatusWorking: "working",
	AgentStatusFailed:  "failed",
	AgentStatusOffline: "offline",
}

var agentStatusFromString = map[string]AgentStatus{
	"idle":    AgentStatusIdle,
	"working": AgentStatusWorking,
	"failed":  AgentStatusFailed,
	"offline": AgentStatusOffline,
}

func (s AgentStatus) String() string { return agentStatusStrings[s] }

func (s AgentStatus) MarshalJSON() ([]byte, error) {
	return json.Marshal(s.String())
}

func (s *AgentStatus) UnmarshalJSON(data []byte) error {
	var str string
	if err := json.Unmarshal(data, &str); err != nil {
		return err
	}
	v, ok := agentStatusFromString[str]
	if !ok {
		return fmt.Errorf("unknown AgentStatus: %s", str)
	}
	*s = v
	return nil
}

// ---------------------------------------------------------------------------
// Swarm Type Enum
// ---------------------------------------------------------------------------
type SwarmType int

const (
	SwarmTypeResearch  SwarmType = iota
	SwarmTypeScraping
	SwarmTypeAnalysis
	SwarmTypeCustom
)

var swarmTypeStrings = map[SwarmType]string{
	SwarmTypeResearch:  "research",
	SwarmTypeScraping:  "scraping",
	SwarmTypeAnalysis:  "analysis",
	SwarmTypeCustom:    "custom",
}

var swarmTypeFromString = map[string]SwarmType{
	"research": SwarmTypeResearch,
	"scraping": SwarmTypeScraping,
	"analysis": SwarmTypeAnalysis,
	"custom":   SwarmTypeCustom,
}

func (s SwarmType) String() string { return swarmTypeStrings[s] }

func (s SwarmType) MarshalJSON() ([]byte, error) {
	return json.Marshal(s.String())
}

func (s *SwarmType) UnmarshalJSON(data []byte) error {
	var str string
	if err := json.Unmarshal(data, &str); err != nil {
		return err
	}
	v, ok := swarmTypeFromString[str]
	if !ok {
		return fmt.Errorf("unknown SwarmType: %s", str)
	}
	*s = v
	return nil
}

// ---------------------------------------------------------------------------
// Swarm Status Enum
// ---------------------------------------------------------------------------
type SwarmStatus int

const (
	SwarmStatusIdle      SwarmStatus = iota
	SwarmStatusActive
	SwarmStatusCompleted
	SwarmStatusFailed
)

var swarmStatusStrings = map[SwarmStatus]string{
	SwarmStatusIdle:      "idle",
	SwarmStatusActive:    "active",
	SwarmStatusCompleted: "completed",
	SwarmStatusFailed:    "failed",
}

var swarmStatusFromString = map[string]SwarmStatus{
	"idle":      SwarmStatusIdle,
	"active":    SwarmStatusActive,
	"completed": SwarmStatusCompleted,
	"failed":    SwarmStatusFailed,
}

func (s SwarmStatus) String() string { return swarmStatusStrings[s] }

func (s SwarmStatus) MarshalJSON() ([]byte, error) {
	return json.Marshal(s.String())
}

func (s *SwarmStatus) UnmarshalJSON(data []byte) error {
	var str string
	if err := json.Unmarshal(data, &str); err != nil {
		return err
	}
	v, ok := swarmStatusFromString[str]
	if !ok {
		return fmt.Errorf("unknown SwarmStatus: %s", str)
	}
	*s = v
	return nil
}

// ---------------------------------------------------------------------------
// Model Tier Enum
// ---------------------------------------------------------------------------
type ModelTier int

const (
	ModelTierFreeUnlimited ModelTier = iota
	ModelTierFreeWindowed
	ModelTierFreeCredit
	ModelTierPaid
)

var modelTierStrings = map[ModelTier]string{
	ModelTierFreeUnlimited: "free_unlimited",
	ModelTierFreeWindowed:  "free_windowed",
	ModelTierFreeCredit:    "free_credit",
	ModelTierPaid:          "paid",
}

var modelTierFromString = map[string]ModelTier{
	"free_unlimited": ModelTierFreeUnlimited,
	"free_windowed":  ModelTierFreeWindowed,
	"free_credit":    ModelTierFreeCredit,
	"paid":           ModelTierPaid,
}

func (t ModelTier) String() string { return modelTierStrings[t] }

func (t ModelTier) MarshalJSON() ([]byte, error) {
	return json.Marshal(t.String())
}

func (t *ModelTier) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := modelTierFromString[s]
	if !ok {
		return fmt.Errorf("unknown ModelTier: %s", s)
	}
	*t = v
	return nil
}

// ---------------------------------------------------------------------------
// Model Strength Enum
// ---------------------------------------------------------------------------
type ModelStrength int

const (
	ModelStrengthCode     ModelStrength = iota
	ModelStrengthReasoning
	ModelStrengthCreative
	ModelStrengthAnalysis
	ModelStrengthFast
	ModelStrengthGeneral
)

var modelStrengthStrings = map[ModelStrength]string{
	ModelStrengthCode:     "code",
	ModelStrengthReasoning: "reasoning",
	ModelStrengthCreative: "creative",
	ModelStrengthAnalysis: "analysis",
	ModelStrengthFast:     "fast",
	ModelStrengthGeneral:  "general",
}

var modelStrengthFromString = map[string]ModelStrength{
	"code":     ModelStrengthCode,
	"reasoning": ModelStrengthReasoning,
	"creative": ModelStrengthCreative,
	"analysis": ModelStrengthAnalysis,
	"fast":     ModelStrengthFast,
	"general":  ModelStrengthGeneral,
}

func (s ModelStrength) String() string { return modelStrengthStrings[s] }

func (s ModelStrength) MarshalJSON() ([]byte, error) {
	return json.Marshal(s.String())
}

func (s *ModelStrength) UnmarshalJSON(data []byte) error {
	var str string
	if err := json.Unmarshal(data, &str); err != nil {
		return err
	}
	v, ok := modelStrengthFromString[str]
	if !ok {
		return fmt.Errorf("unknown ModelStrength: %s", str)
	}
	*s = v
	return nil
}

// ---------------------------------------------------------------------------
// Endpoint Type Enum
// ---------------------------------------------------------------------------
type EndpointType int

const (
	EndpointTypeAPI          EndpointType = iota
	EndpointTypeWebInterface
)

var endpointTypeStrings = map[EndpointType]string{
	EndpointTypeAPI:          "api",
	EndpointTypeWebInterface: "web_interface",
}

var endpointTypeFromString = map[string]EndpointType{
	"api":           EndpointTypeAPI,
	"web_interface": EndpointTypeWebInterface,
}

func (e EndpointType) String() string { return endpointTypeStrings[e] }

func (e EndpointType) MarshalJSON() ([]byte, error) {
	return json.Marshal(e.String())
}

func (e *EndpointType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := endpointTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown EndpointType: %s", s)
	}
	*e = v
	return nil
}

// ---------------------------------------------------------------------------
// Key Type Enum (Vault)
// ---------------------------------------------------------------------------
type KeyType int

const (
	KeyTypeAPIKey     KeyType = iota
	KeyTypeOAuthToken
	KeyTypeSSHKey
	KeyTypePassword
)

var keyTypeStrings = map[KeyType]string{
	KeyTypeAPIKey:     "api_key",
	KeyTypeOAuthToken: "oauth_token",
	KeyTypeSSHKey:     "ssh_key",
	KeyTypePassword:   "password",
}

var keyTypeFromString = map[string]KeyType{
	"api_key":     KeyTypeAPIKey,
	"oauth_token": KeyTypeOAuthToken,
	"ssh_key":     KeyTypeSSHKey,
	"password":    KeyTypePassword,
}

func (k KeyType) String() string { return keyTypeStrings[k] }

func (k KeyType) MarshalJSON() ([]byte, error) {
	return json.Marshal(k.String())
}

func (k *KeyType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := keyTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown KeyType: %s", s)
	}
	*k = v
	return nil
}

// ---------------------------------------------------------------------------
// Fact Type Enum (Memory)
// ---------------------------------------------------------------------------
type FactType int

const (
	FactTypePreference   FactType = iota
	FactTypePattern
	FactTypeRelationship
	FactTypeContext
	FactTypeSkill
)

var factTypeStrings = map[FactType]string{
	FactTypePreference:   "preference",
	FactTypePattern:      "pattern",
	FactTypeRelationship: "relationship",
	FactTypeContext:      "context",
	FactTypeSkill:        "skill",
}

var factTypeFromString = map[string]FactType{
	"preference":   FactTypePreference,
	"pattern":      FactTypePattern,
	"relationship": FactTypeRelationship,
	"context":      FactTypeContext,
	"skill":        FactTypeSkill,
}

func (f FactType) String() string { return factTypeStrings[f] }

func (f FactType) MarshalJSON() ([]byte, error) {
	return json.Marshal(f.String())
}

func (f *FactType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := factTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown FactType: %s", s)
	}
	*f = v
	return nil
}

// ---------------------------------------------------------------------------
// Micro Agent Type Enum
// ---------------------------------------------------------------------------
type MicroAgentType int

const (
	MicroAgentTypeDailyBriefing  MicroAgentType = iota
	MicroAgentTypeHealthMonitor
	MicroAgentTypeCronRunner
	MicroAgentTypeScriptWriter
	MicroAgentTypeWorkflowEngine
	MicroAgentTypeLogWatcher
	MicroAgentTypeCostTracker
	MicroAgentTypeBackupManager
	MicroAgentTypeSecurityScanner
	MicroAgentTypeEmailProcessor
	MicroAgentTypeSyncAgent
	MicroAgentTypeMetricCollector
	MicroAgentTypeUpdateChecker
	MicroAgentTypeMemoryPruner
	MicroAgentTypeCustom
)

var microAgentTypeStrings = map[MicroAgentType]string{
	MicroAgentTypeDailyBriefing:  "daily_briefing",
	MicroAgentTypeHealthMonitor:  "health_monitor",
	MicroAgentTypeCronRunner:     "cron_runner",
	MicroAgentTypeScriptWriter:   "script_writer",
	MicroAgentTypeWorkflowEngine: "workflow_engine",
	MicroAgentTypeLogWatcher:     "log_watcher",
	MicroAgentTypeCostTracker:    "cost_tracker",
	MicroAgentTypeBackupManager:  "backup_manager",
	MicroAgentTypeSecurityScanner: "security_scanner",
	MicroAgentTypeEmailProcessor: "email_processor",
	MicroAgentTypeSyncAgent:      "sync_agent",
	MicroAgentTypeMetricCollector: "metric_collector",
	MicroAgentTypeUpdateChecker:  "update_checker",
	MicroAgentTypeMemoryPruner:   "memory_pruner",
	MicroAgentTypeCustom:         "custom",
}

var microAgentTypeFromString = map[string]MicroAgentType{
	"daily_briefing":  MicroAgentTypeDailyBriefing,
	"health_monitor":  MicroAgentTypeHealthMonitor,
	"cron_runner":     MicroAgentTypeCronRunner,
	"script_writer":   MicroAgentTypeScriptWriter,
	"workflow_engine": MicroAgentTypeWorkflowEngine,
	"log_watcher":     MicroAgentTypeLogWatcher,
	"cost_tracker":    MicroAgentTypeCostTracker,
	"backup_manager":  MicroAgentTypeBackupManager,
	"security_scanner": MicroAgentTypeSecurityScanner,
	"email_processor": MicroAgentTypeEmailProcessor,
	"sync_agent":      MicroAgentTypeSyncAgent,
	"metric_collector": MicroAgentTypeMetricCollector,
	"update_checker":  MicroAgentTypeUpdateChecker,
	"memory_pruner":   MicroAgentTypeMemoryPruner,
	"custom":          MicroAgentTypeCustom,
}

func (m MicroAgentType) String() string { return microAgentTypeStrings[m] }

func (m MicroAgentType) MarshalJSON() ([]byte, error) {
	return json.Marshal(m.String())
}

func (m *MicroAgentType) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	v, ok := microAgentTypeFromString[s]
	if !ok {
		return fmt.Errorf("unknown MicroAgentType: %s", s)
	}
	*m = v
	return nil
}

// =============================================================================
// Core Message Envelope
// =============================================================================

// NexusMessage is the universal envelope for all inter-service communication.
type NexusMessage struct {
	ID             string                 `json:"id"`
	Source         string                 `json:"source"`
	Target         string                 `json:"target"`
	MsgType        MessageType            `json:"msgType"`
	Payload        map[string]interface{} `json:"payload"`
	Timestamp      int64                  `json:"timestamp"`
	CorrelationID  string                 `json:"correlationId"`
}

// =============================================================================
// Task Types
// =============================================================================

// TaskRequest represents a unit of work to be processed by an agent or swarm.
type TaskRequest struct {
	ID             string      `json:"id"`
	TaskType       TaskType    `json:"taskType"`
	Prompt         string      `json:"prompt"`
	Priority       Priority    `json:"priority"`
	PreferredModel *string     `json:"preferredModel,omitempty"`
	Context        interface{} `json:"context"`
	ParentTaskID   *string     `json:"parentTaskId,omitempty"`
	TimeoutMs      uint64      `json:"timeoutMs"`
}

// TaskResult is returned after a task completes or fails.
type TaskResult struct {
	TaskID              string     `json:"taskId"`
	Status              TaskStatus `json:"status"`
	Output              string     `json:"output"`
	Error               *string    `json:"error,omitempty"`
	ModelUsed           string     `json:"modelUsed"`
	TokensUsed          uint64     `json:"tokensUsed"`
	DurationMs          uint64     `json:"durationMs"`
	Artifacts           []string   `json:"artifacts"`
}

// =============================================================================
// Agent Types
// =============================================================================

// AgentInfo describes a single agent instance in the system.
type AgentInfo struct {
	AgentID       string      `json:"agentId"`
	AgentType     AgentType   `json:"agentType"`
	Status        AgentStatus `json:"status"`
	CurrentTask   *string     `json:"currentTask,omitempty"`
	Capabilities  []string    `json:"capabilities"`
	TrustScore    uint32      `json:"trustScore"`
	MemoryUsageMb float64     `json:"memoryUsageMb"`
}

// =============================================================================
// Swarm Types
// =============================================================================

// SwarmInfo describes a coordinated group of agents.
type SwarmInfo struct {
	SwarmID        string      `json:"swarmId"`
	SwarmType      SwarmType   `json:"swarmType"`
	Status         SwarmStatus `json:"status"`
	AgentCount     uint32      `json:"agentCount"`
	TasksCompleted uint32      `json:"tasksCompleted"`
	TasksPending   uint32      `json:"tasksPending"`
	CreatedAt      string      `json:"createdAt"`
}

// =============================================================================
// Model Types
// =============================================================================

// ModelInfo describes an LLM model available to the system.
type ModelInfo struct {
	ModelID          string           `json:"modelId"`
	Provider         string           `json:"provider"`
	DisplayName      string           `json:"displayName"`
	Tier             ModelTier        `json:"tier"`
	Strength         []ModelStrength  `json:"strength"`
	CostPer1mTokens  float64          `json:"costPer1mTokens"`
	RateLimitPerMin  uint32           `json:"rateLimitPerMin"`
	RateLimitPerDay  uint32           `json:"rateLimitPerDay"`
	WindowSize       uint32           `json:"windowSize"`
	WindowResetHours uint32           `json:"windowResetHours"`
	Available        bool             `json:"available"`
	EndpointType     EndpointType     `json:"endpointType"`
}

// =============================================================================
// Vault Types
// =============================================================================

// VaultEntry stores an encrypted credential.
type VaultEntry struct {
	ID             string  `json:"id"`
	Service        string  `json:"service"`
	KeyType        KeyType `json:"keyType"`
	EncryptedValue string  `json:"encryptedValue"`
	CreatedAt      string  `json:"createdAt"`
	LastUsed       string  `json:"lastUsed"`
	LastVerified   string  `json:"lastVerified"`
	IsValid        bool    `json:"isValid"`
}

// =============================================================================
// Storage Types
// =============================================================================

// StorageFile represents a file in the shared storage system.
type StorageFile struct {
	ID         string   `json:"id"`
	Filename   string   `json:"filename"`
	Path       string   `json:"path"`
	SizeBytes  uint64   `json:"sizeBytes"`
	MimeType   string   `json:"mimeType"`
	CreatedBy  string   `json:"createdBy"`
	CreatedAt  string   `json:"createdAt"`
	ModifiedAt string   `json:"modifiedAt"`
	Tags       []string `json:"tags"`
	IsDeleted  bool     `json:"isDeleted"`
}

// =============================================================================
// Memory Types
// =============================================================================

// MemoryFact represents a piece of knowledge the system has learned.
type MemoryFact struct {
	ID                   string   `json:"id"`
	FactType             FactType `json:"factType"`
	Content              string   `json:"content"`
	Confidence           float64  `json:"confidence"`
	AccessCount          uint32   `json:"accessCount"`
	CreatedAt            string   `json:"createdAt"`
	LastAccessed         string   `json:"lastAccessed"`
	SourceConversationID string   `json:"sourceConversationId"`
}

// =============================================================================
// Trust Types
// =============================================================================

// TrustAction defines the trust policy for a category of actions.
type TrustAction struct {
	ActionCategory       string `json:"actionCategory"`
	CurrentScore         uint32 `json:"currentScore"`
	RequiredApprovals    uint32 `json:"requiredApprovals"`
	AutoExecute          bool   `json:"autoExecute"`
	TotalExecutions      uint32 `json:"totalExecutions"`
	SuccessfulExecutions uint32 `json:"successfulExecutions"`
	FailedExecutions     uint32 `json:"failedExecutions"`
}

// =============================================================================
// Micro Agent Types
// =============================================================================

// MicroAgentConfig defines a background micro-agent with optional scheduling.
type MicroAgentConfig struct {
	ID            string          `json:"id"`
	Name          string          `json:"name"`
	AgentType     MicroAgentType  `json:"agentType"`
	Schedule      string          `json:"schedule"`
	Enabled       bool            `json:"enabled"`
	LLMNeeded     bool            `json:"llmNeeded"`
	MemoryLimitMb uint32          `json:"memoryLimitMb"`
	LastRun       string          `json:"lastRun"`
	NextRun       string          `json:"nextRun"`
	RunCount      uint32          `json:"runCount"`
	ErrorCount    uint32          `json:"errorCount"`
}

// =============================================================================
// Free Tier Status Types
// =============================================================================

// FreeTierStatus tracks usage of a free-tier model's rate window.
type FreeTierStatus struct {
	ModelID        string    `json:"modelId"`
	Tier           ModelTier `json:"tier"`
	UsedThisPeriod uint32    `json:"usedThisPeriod"`
	LimitThisPeriod uint32   `json:"limitThisPeriod"`
	ResetsAt       string    `json:"resetsAt"`
	IsAvailable    bool      `json:"isAvailable"`
}

// =============================================================================
// API Key Detection Types
// =============================================================================

// APIKeyDetection represents a discovered API key or credential.
type APIKeyDetection struct {
	DetectedService string  `json:"detectedService"`
	KeyPattern      string  `json:"keyPattern"`
	Confidence      float64 `json:"confidence"`
	NeedsContext    bool    `json:"needsContext"`
}
