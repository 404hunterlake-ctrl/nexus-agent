package swarm

import (
	"context"
	"fmt"
	"log"
	"time"

	"github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/agent"
	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// CustomTaskHandler is a user-defined function that processes a task within
// a custom swarm. It receives the task payload and must return a result
// payload or an error.
type CustomTaskHandler func(ctx context.Context, payload map[string]interface{}) (map[string]interface{}, error)

// CustomSwarmConfig defines the configuration for a user-defined swarm.
type CustomSwarmConfig struct {
	ID          string
	AgentCount  int
	MaxAgents   int
	TaskHandler CustomTaskHandler
	// TaskBufferSize is the capacity of the task channel.
	TaskBufferSize int
	// ScaleUpThreshold triggers auto-scaling.
	ScaleUpThreshold int
	// IdleTimeout before an idle agent is removed.
	IdleTimeout time.Duration
}

// CustomSwarm is a user-defined swarm with a custom task handler function.
// It supports configurable agent count, task type, and result format.
type CustomSwarm struct {
	*Swarm
	ipc IPCClient
}

// NewCustomSwarm creates a CustomSwarm with the given configuration.
func NewCustomSwarm(cfg CustomSwarmConfig, ipcClient IPCClient) (*CustomSwarm, error) {
	cs := &CustomSwarm{
		ipc: ipcClient,
	}

	if cfg.AgentCount < 1 {
		cfg.AgentCount = 2
	}
	if cfg.MaxAgents < cfg.AgentCount {
		cfg.MaxAgents = cfg.AgentCount
	}
	if cfg.TaskBufferSize < 1 {
		cfg.TaskBufferSize = 500
	}
	if cfg.ScaleUpThreshold < 1 {
		cfg.ScaleUpThreshold = 20
	}
	if cfg.IdleTimeout < time.Second {
		cfg.IdleTimeout = 60 * time.Second
	}

	// Wrap the CustomTaskHandler into the agent.TaskHandler interface.
	handler := func(ctx context.Context, payload map[string]interface{}) (map[string]interface{}, error) {
		return cfg.TaskHandler(ctx, payload)
	}

	swarmCfg := SwarmConfig{
		ID:          cfg.ID,
		SwarmType:   nexus.SwarmTypeCustom,
		AgentCount:  cfg.AgentCount,
		MaxAgents:   cfg.MaxAgents,
		AgentType:   nexus.AgentTypeMicro,
		TaskHandler: handler,
		TaskBufferSize:  cfg.TaskBufferSize,
		ScaleUpThreshold: cfg.ScaleUpThreshold,
		IdleTimeout:      cfg.IdleTimeout,
	}

	sw, err := NewSwarm(swarmCfg)
	if err != nil {
		return nil, fmt.Errorf("create custom swarm: %w", err)
	}
	cs.Swarm = sw
	return cs, nil
}

// SubmitTask adds a custom task to the swarm.
func (cs *CustomSwarm) SubmitTask(taskID string, payload map[string]interface{}) error {
	return cs.Submit(taskID, payload)
}

// SubmitTaskWithResult adds a custom task and returns a result channel.
func (cs *CustomSwarm) SubmitTaskWithResult(taskID string, payload map[string]interface{}) (<-chan *agent.AgentResult, error) {
	return cs.SubmitWithResult(taskID, payload)
}

// IPC returns the IPC client for custom swarm handlers that need
// to communicate with the Rust core or Python AI layer.
func (cs *CustomSwarm) IPC() IPCClient {
	return cs.ipc
}

// DefaultCustomHandler provides a simple pass-through handler that logs
// the task and returns a basic acknowledgement. Useful as a starting point
// or for testing.
func DefaultCustomHandler(ctx context.Context, payload map[string]interface{}) (map[string]interface{}, error) {
	log.Printf("custom-swarm: processing task with payload keys: %v", payloadKeys(payload))
	return map[string]interface{}{
		"status":    "completed",
		"processed": true,
		"taskType":  "custom",
	}, nil
}

// payloadKeys returns the keys of a payload map for logging.
func payloadKeys(p map[string]interface{}) []string {
	keys := make([]string, 0, len(p))
	for k := range p {
		keys = append(keys, k)
	}
	return keys
}
