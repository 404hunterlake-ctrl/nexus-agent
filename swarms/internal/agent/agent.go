// Package agent implements individual swarm agents that run as goroutines
// and process tasks from a shared channel.
package agent

import (
	"context"
	"fmt"
	"log"
	"sync"
	"sync/atomic"
	"time"

	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// TaskHandler is the function signature for processing a single task within
// an agent goroutine. It receives the task payload and must return a result
// payload or an error.
type TaskHandler func(ctx context.Context, task map[string]interface{}) (map[string]interface{}, error)

// AgentStatus represents the current state of an agent.
type AgentStatus int

const (
	AgentStatusIdle AgentStatus = iota
	AgentStatusBusy
	AgentStatusFailed
	AgentStatusStopped
)

func (s AgentStatus) String() string {
	switch s {
	case AgentStatusIdle:
		return "idle"
	case AgentStatusBusy:
		return "busy"
	case AgentStatusFailed:
		return "failed"
	case AgentStatusStopped:
		return "stopped"
	default:
		return "unknown"
	}
}

// TaskWrapper wraps a task with metadata for internal processing.
type TaskWrapper struct {
	ID      string
	Payload map[string]interface{}
	// ResultCh is where the agent sends its result. If nil, results go
	// to the swarm's result channel.
	ResultCh chan<- *AgentResult
}

// AgentResult is the output from processing a single task.
type AgentResult struct {
	TaskID  string
	Status  nexus.TaskStatus
	Output  map[string]interface{}
	Error   error
	AgentID string
}

// Agent is a single goroutine-based worker that processes tasks from a channel.
type Agent struct {
	id       string
	agentType nexus.AgentType
	handler  TaskHandler

	taskCh  <-chan *TaskWrapper
	resultCh chan<- *AgentResult

	status    atomic.Int32 // stores AgentStatus as int32
	taskCount atomic.Uint64
	failCount atomic.Uint64

	ctx    context.Context
	cancel context.CancelFunc
	wg     sync.WaitGroup
}

// NewAgent creates a new Agent with the given ID, handler, and channels.
// The agent does not start running until Start() is called.
func NewAgent(id string, agentType nexus.AgentType, handler TaskHandler, taskCh <-chan *TaskWrapper, resultCh chan<- *AgentResult) *Agent {
	ctx, cancel := context.WithCancel(context.Background())
	return &Agent{
		id:        id,
		agentType: agentType,
		handler:   handler,
		taskCh:    taskCh,
		resultCh:  resultCh,
		ctx:       ctx,
		cancel:    cancel,
	}
}

// Start launches the agent's goroutine.
func (a *Agent) Start() {
	a.setStatus(AgentStatusIdle)
	a.wg.Add(1)
	go a.run()
}

// Stop signals the agent to stop and waits for its goroutine to finish.
// It will not interrupt a running task; the current task will complete.
func (a *Agent) Stop() {
	a.cancel()
	a.wg.Wait()
	a.setStatus(AgentStatusStopped)
}

// ID returns the agent's unique identifier.
func (a *Agent) ID() string {
	return a.id
}

// Status returns the agent's current status.
func (a *Agent) Status() AgentStatus {
	return AgentStatus(a.status.Load())
}

// TaskCount returns the number of tasks this agent has processed.
func (a *Agent) TaskCount() uint64 {
	return a.taskCount.Load()
}

// FailCount returns the number of tasks that resulted in errors.
func (a *Agent) FailCount() uint64 {
	return a.failCount.Load()
}

// Info returns a snapshot of the agent's state as an AgentInfo struct.
func (a *Agent) Info() nexus.AgentInfo {
	status := a.Status()
	var agentStatus nexus.AgentStatus
	switch status {
	case AgentStatusIdle:
		agentStatus = nexus.AgentStatusIdle
	case AgentStatusBusy:
		agentStatus = nexus.AgentStatusWorking
	case AgentStatusFailed:
		agentStatus = nexus.AgentStatusFailed
	case AgentStatusStopped:
		agentStatus = nexus.AgentStatusOffline
	default:
		agentStatus = nexus.AgentStatusOffline
	}

	var currentTask *string
	if status == AgentStatusBusy {
		ct := "active" // placeholder; real task ID set in run()
		currentTask = &ct
	}

	return nexus.AgentInfo{
		AgentID:      a.id,
		AgentType:    a.agentType,
		Status:       agentStatus,
		CurrentTask:  currentTask,
		Capabilities: []string{a.agentType.String()},
		TrustScore:   100,
	}
}

// ---------------------------------------------------------------------------
// Internal
// ---------------------------------------------------------------------------

func (a *Agent) setStatus(s AgentStatus) {
	a.status.Store(int32(s))
}

func (a *Agent) run() {
	defer a.wg.Done()

	for {
		select {
		case <-a.ctx.Done():
			return

		case task, ok := <-a.taskCh:
			if !ok {
				// Channel closed.
				return
			}
			a.processTask(task)
		}
	}
}

func (a *Agent) processTask(task *TaskWrapper) {
	a.setStatus(AgentStatusBusy)
	defer a.setStatus(AgentStatusIdle)

	a.taskCount.Add(1)

	result := &AgentResult{
		TaskID:  task.ID,
		AgentID: a.id,
	}

	// Create a per-task timeout context.
	taskTimeout := extractTimeout(task.Payload, 60*time.Second)
	taskCtx, taskCancel := context.WithTimeout(a.ctx, taskTimeout)
	defer taskCancel()

	output, err := a.handler(taskCtx, task.Payload)
	if err != nil {
		result.Status = nexus.TaskStatusFailed
		result.Error = err
		a.failCount.Add(1)
		log.Printf("agent %s: task %s failed: %v", a.id, task.ID, err)
	} else {
		result.Status = nexus.TaskStatusSuccess
		result.Output = output
	}

	// Send result to the appropriate channel.
	if task.ResultCh != nil {
		select {
		case task.ResultCh <- result:
		default:
			log.Printf("agent %s: dropped result for task %s (result channel full)", a.id, task.ID)
		}
	} else if a.resultCh != nil {
		select {
		case a.resultCh <- result:
		default:
			log.Printf("agent %s: dropped result for task %s (swarm result channel full)", a.id, task.ID)
		}
	}
}

// extractTimeout reads a "timeoutMs" field from the payload and converts
// it to a time.Duration, clamped to [1s, max].
func extractTimeout(payload map[string]interface{}, max time.Duration) time.Duration {
	if payload == nil {
		return max
	}
	raw, ok := payload["timeoutMs"]
	if !ok {
		return max
	}
	switch v := raw.(type) {
	case float64:
		d := time.Duration(v) * time.Millisecond
		if d < time.Second {
			return time.Second
		}
		if d > max {
			return max
		}
		return d
	case int:
		d := time.Duration(v) * time.Millisecond
		if d < time.Second {
			return time.Second
		}
		if d > max {
			return max
		}
		return d
	default:
		return max
	}
}

// FormatAgentError creates a formatted error for agent failures.
func FormatAgentError(agentID, taskID string, err error) error {
	return fmt.Errorf("agent %s: task %s: %w", agentID, taskID, err)
}
