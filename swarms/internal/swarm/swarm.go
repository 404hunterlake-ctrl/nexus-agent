// Package swarm implements the core Swarm type and specialised swarm variants
// for the NEXUS concurrent task execution engine.
package swarm

import (
	"context"
	"fmt"
	"log"
	"sync"
	"sync/atomic"
	"time"

	"github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/agent"
	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// Swarm is the core concurrent task execution engine. It manages a pool of
// goroutine-based agents that process tasks from a shared channel.
type Swarm struct {
	id        string
	swarmType nexus.SwarmType
	status    atomic.Int32 // nexus.SwarmStatus as int32

	taskCh   chan *agent.TaskWrapper
	resultCh chan *agent.AgentResult
	pool     *agent.Pool

	tasksCompleted atomic.Uint64
	tasksPending   atomic.Uint64
	tasksSubmitted atomic.Uint64

	createdAt time.Time

	mu     sync.Mutex
	ctx    context.Context
	cancel context.CancelFunc
	wg     sync.WaitGroup
}

// SwarmConfig holds the configuration for creating a new Swarm.
type SwarmConfig struct {
	ID          string
	SwarmType   nexus.SwarmType
	AgentCount  int
	MaxAgents   int
	AgentType   nexus.AgentType
	TaskHandler agent.TaskHandler
	// TaskBufferSize is the capacity of the task channel. 0 = unbuffered.
	TaskBufferSize int
	// ScaleUpThreshold is the queue depth that triggers auto-scaling.
	ScaleUpThreshold int
	// IdleTimeout is how long before an idle agent is removed.
	IdleTimeout time.Duration
}

// NewSwarm creates a new Swarm with the given configuration.
func NewSwarm(cfg SwarmConfig) (*Swarm, error) {
	if cfg.AgentCount < 1 {
		return nil, fmt.Errorf("agent count must be >= 1, got %d", cfg.AgentCount)
	}
	if cfg.MaxAgents < cfg.AgentCount {
		cfg.MaxAgents = cfg.AgentCount
	}
	if cfg.TaskBufferSize < 1 {
		cfg.TaskBufferSize = 1000
	}
	if cfg.ScaleUpThreshold < 1 {
		cfg.ScaleUpThreshold = 10
	}
	if cfg.IdleTimeout < time.Second {
		cfg.IdleTimeout = 60 * time.Second
	}

	ctx, cancel := context.WithCancel(context.Background())

	taskCh := make(chan *agent.TaskWrapper, cfg.TaskBufferSize)
	resultCh := make(chan *agent.AgentResult, cfg.TaskBufferSize)

	poolCfg := agent.PoolConfig{
		MinAgents:          cfg.AgentCount,
		MaxAgents:          cfg.MaxAgents,
		ScaleUpThreshold:   cfg.ScaleUpThreshold,
		IdleTimeout:        cfg.IdleTimeout,
		ScaleCheckInterval: 5 * time.Second,
		AgentType:          cfg.AgentType,
	}

	pool := agent.NewPool(poolCfg, cfg.TaskHandler, taskCh, resultCh)

	s := &Swarm{
		id:        cfg.ID,
		swarmType: cfg.SwarmType,
		taskCh:    taskCh,
		resultCh:  resultCh,
		pool:      pool,
		createdAt: time.Now().UTC(),
		ctx:       ctx,
		cancel:    cancel,
	}
	s.setStatus(nexus.SwarmStatusIdle)

	return s, nil
}

// Start launches the agent pool and begins processing tasks.
func (s *Swarm) Start() error {
	s.setStatus(nexus.SwarmStatusActive)
	if err := s.pool.Start(); err != nil {
		s.setStatus(nexus.SwarmStatusFailed)
		return fmt.Errorf("start agent pool: %w", err)
	}

	// Start the result collector.
	s.wg.Add(1)
	go s.collectResults()

	log.Printf("swarm %s: started with %d agents", s.id, s.pool.AgentCount())
	return nil
}

// Stop gracefully shuts down the swarm. It cancels the context, stops the
// agent pool, and waits for all goroutines to finish.
func (s *Swarm) Stop() {
	log.Printf("swarm %s: stopping...", s.id)
	s.cancel()
	s.pool.Stop()
	s.wg.Wait()
	s.setStatus(nexus.SwarmStatusCompleted)
	log.Printf("swarm %s: stopped (completed=%d, submitted=%d)", s.id, s.tasksCompleted.Load(), s.tasksSubmitted.Load())
}

// Submit adds a task to the swarm for processing. It returns an error if
// the swarm is not active or the task channel is full.
func (s *Swarm) Submit(taskID string, payload map[string]interface{}) error {
	if s.Status() != nexus.SwarmStatusActive {
		return fmt.Errorf("swarm %s is not active (status=%s)", s.id, s.Status())
	}

	wrapper := &agent.TaskWrapper{
		ID:      taskID,
		Payload: payload,
	}

	select {
	case s.taskCh <- wrapper:
		s.tasksSubmitted.Add(1)
		s.tasksPending.Add(1)
		return nil
	case <-s.ctx.Done():
		return fmt.Errorf("swarm %s is shutting down", s.id)
	default:
		return fmt.Errorf("swarm %s task channel full (try again later)", s.id)
	}
}

// SubmitWithResult adds a task and returns a channel that will receive the result.
// This is useful for request/response style processing.
func (s *Swarm) SubmitWithResult(taskID string, payload map[string]interface{}) (<-chan *agent.AgentResult, error) {
	if s.Status() != nexus.SwarmStatusActive {
		return nil, fmt.Errorf("swarm %s is not active (status=%s)", s.id, s.Status())
	}

	resultCh := make(chan *agent.AgentResult, 1)
	wrapper := &agent.TaskWrapper{
		ID:       taskID,
		Payload:  payload,
		ResultCh: resultCh,
	}

	select {
	case s.taskCh <- wrapper:
		s.tasksSubmitted.Add(1)
		s.tasksPending.Add(1)
		return resultCh, nil
	case <-s.ctx.Done():
		return nil, fmt.Errorf("swarm %s is shutting down", s.id)
	default:
		return nil, fmt.Errorf("swarm %s task channel full", s.id)
	}
}

// Results returns the read-only channel for collecting all agent results.
func (s *Swarm) Results() <-chan *agent.AgentResult {
	return s.resultCh
}

// Status returns the current swarm status.
func (s *Swarm) Status() nexus.SwarmStatus {
	return nexus.SwarmStatus(s.status.Load())
}

// ID returns the swarm's unique identifier.
func (s *Swarm) ID() string {
	return s.id
}

// Type returns the swarm type.
func (s *Swarm) Type() nexus.SwarmType {
	return s.swarmType
}

// AgentCount returns the current number of agents.
func (s *Swarm) AgentCount() int {
	return s.pool.AgentCount()
}

// AddAgent dynamically adds an agent to the swarm.
func (s *Swarm) AddAgent() error {
	return s.pool.AddAgent()
}

// RemoveAgent dynamically removes an idle agent from the swarm.
func (s *Swarm) RemoveAgent() bool {
	return s.pool.RemoveAgent()
}

// Info returns a SwarmInfo snapshot for the protocol.
func (s *Swarm) Info() nexus.SwarmInfo {
	pending := s.tasksPending.Load()
	completed := s.tasksCompleted.Load()

	return nexus.SwarmInfo{
		SwarmID:        s.id,
		SwarmType:      s.swarmType,
		Status:         s.Status(),
		AgentCount:     uint32(s.pool.AgentCount()),
		TasksCompleted: uint32(completed),
		TasksPending:   uint32(pending),
		CreatedAt:      s.createdAt.Format(time.RFC3339),
	}
}

// ---------------------------------------------------------------------------
// Internal
// ---------------------------------------------------------------------------

func (s *Swarm) setStatus(status nexus.SwarmStatus) {
	s.status.Store(int32(status))
}

func (s *Swarm) collectResults() {
	defer s.wg.Done()

	for {
		select {
		case <-s.ctx.Done():
			// Drain remaining results.
			for {
				select {
				case _, ok := <-s.resultCh:
					if !ok {
						return
					}
					s.tasksCompleted.Add(1)
					s.tasksPending.Add(^uint64(0)) // decrement
				default:
					return
				}
			}
		case result, ok := <-s.resultCh:
			if !ok {
				return
			}
			s.tasksCompleted.Add(1)
			// Decrement pending (underflow-safe via subtraction wrapping).
			if s.tasksPending.Load() > 0 {
				s.tasksPending.Add(^uint64(0))
			}

			// If a task failed, update swarm status to partial only
			// if we haven't already failed entirely.
			if result.Status == nexus.TaskStatusFailed {
				log.Printf("swarm %s: task %s failed (agent %s): %v", s.id, result.TaskID, result.AgentID, result.Error)
			}
		}
	}
}
