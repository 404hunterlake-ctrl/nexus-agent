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

// PoolConfig controls the behaviour of an agent pool.
type PoolConfig struct {
	// MinAgents is the minimum number of agents always running.
	MinAgents int

	// MaxAgents is the upper bound for the pool.
	MaxAgents int

	// ScaleUpThreshold is the queue length at which the pool adds agents.
	// When len(taskCh) >= ScaleUpThreshold, new agents are spawned.
	ScaleUpThreshold int

	// IdleTimeout is how long an agent must be idle before it can be removed
	// during a scale-down event.
	IdleTimeout time.Duration

	// ScaleCheckInterval is how often the pool checks whether to scale.
	ScaleCheckInterval time.Duration

	// AgentType is the type assigned to all agents in this pool.
	AgentType nexus.AgentType
}

// DefaultPoolConfig returns a PoolConfig with sensible defaults.
func DefaultPoolConfig() PoolConfig {
	return PoolConfig{
		MinAgents:          2,
		MaxAgents:          50,
		ScaleUpThreshold:   10,
		IdleTimeout:        60 * time.Second,
		ScaleCheckInterval: 5 * time.Second,
		AgentType:          nexus.AgentTypeMicro,
	}
}

// Pool manages a dynamic set of agents that share a task channel and result channel.
type Pool struct {
	config   PoolConfig
	handler  TaskHandler
	taskCh   chan *TaskWrapper
	resultCh chan *AgentResult

	mu     sync.Mutex
	agents map[string]*Agent
	seq    atomic.Uint64

	ctx    context.Context
	cancel context.CancelFunc
	wg     sync.WaitGroup
}

// NewPool creates a new agent pool. Call Start() to begin processing.
func NewPool(config PoolConfig, handler TaskHandler, taskCh chan *TaskWrapper, resultCh chan *AgentResult) *Pool {
	ctx, cancel := context.WithCancel(context.Background())
	return &Pool{
		config:   config,
		handler:  handler,
		taskCh:   taskCh,
		resultCh: resultCh,
		agents:   make(map[string]*Agent),
		ctx:      ctx,
		cancel:   cancel,
	}
}

// Start launches the initial set of agents and the auto-scaling goroutine.
func (p *Pool) Start() error {
	if p.config.MinAgents < 1 {
		return fmt.Errorf("pool min agents must be >= 1, got %d", p.config.MinAgents)
	}
	if p.config.MaxAgents < p.config.MinAgents {
		return fmt.Errorf("pool max agents (%d) must be >= min agents (%d)", p.config.MaxAgents, p.config.MinAgents)
	}

	// Spawn minimum agents.
	for i := 0; i < p.config.MinAgents; i++ {
		if err := p.addAgent(); err != nil {
			return fmt.Errorf("failed to start initial agents: %w", err)
		}
	}

	// Start the auto-scaling monitor.
	p.wg.Add(1)
	go p.scaleLoop()

	log.Printf("pool: started with %d agents (min=%d, max=%d)", p.config.MinAgents, p.config.MinAgents, p.config.MaxAgents)
	return nil
}

// Stop shuts down all agents and the scaling goroutine.
func (p *Pool) Stop() {
	p.cancel()
	p.wg.Wait()

	p.mu.Lock()
	defer p.mu.Unlock()
	for id, a := range p.agents {
		a.Stop()
		delete(p.agents, id)
	}
	log.Printf("pool: all agents stopped")
}

// AgentCount returns the current number of agents.
func (p *Pool) AgentCount() int {
	p.mu.Lock()
	defer p.mu.Unlock()
	return len(p.agents)
}

// AddAgent dynamically adds a new agent to the pool.
func (p *Pool) AddAgent() error {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.addAgentLocked()
}

// RemoveAgent stops and removes one idle agent from the pool.
// Returns false if no idle agent could be found or the pool is at minimum.
func (p *Pool) RemoveAgent() bool {
	p.mu.Lock()
	defer p.mu.Unlock()

	if len(p.agents) <= p.config.MinAgents {
		return false
	}

	// Find the first idle agent.
	for id, a := range p.agents {
		if a.Status() == AgentStatusIdle {
			a.Stop()
			delete(p.agents, id)
			log.Printf("pool: removed agent %s (pool size now %d)", id, len(p.agents))
			return true
		}
	}
	return false
}

// Status returns a snapshot of all agents in the pool.
func (p *Pool) Status() []nexus.AgentInfo {
	p.mu.Lock()
	defer p.mu.Unlock()

	infos := make([]nexus.AgentInfo, 0, len(p.agents))
	for _, a := range p.agents {
		infos = append(infos, a.Info())
	}
	return infos
}

// ---------------------------------------------------------------------------
// Internal
// ---------------------------------------------------------------------------

func (p *Pool) addAgent() error {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.addAgentLocked()
}

func (p *Pool) addAgentLocked() error {
	if len(p.agents) >= p.config.MaxAgents {
		return fmt.Errorf("pool at max capacity (%d)", p.config.MaxAgents)
	}
	id := fmt.Sprintf("agent-%d", p.seq.Add(1))
	a := NewAgent(id, p.config.AgentType, p.handler, p.taskCh, p.resultCh)
	a.Start()
	p.agents[id] = a
	log.Printf("pool: added agent %s (pool size now %d)", id, len(p.agents))
	return nil
}

func (p *Pool) scaleLoop() {
	defer p.wg.Done()

	ticker := time.NewTicker(p.config.ScaleCheckInterval)
	defer ticker.Stop()

	for {
		select {
		case <-p.ctx.Done():
			return
		case <-ticker.C:
			p.autoScale()
		}
	}
}

func (p *Pool) autoScale() {
	queueLen := len(p.taskCh)

	p.mu.Lock()
	agentCount := len(p.agents)
	p.mu.Unlock()

	// Scale up: queue is backing up.
	if queueLen >= p.config.ScaleUpThreshold && agentCount < p.config.MaxAgents {
		// Add agents proportional to the backlog, but cap at max.
		toAdd := (queueLen / p.config.ScaleUpThreshold)
		if toAdd < 1 {
			toAdd = 1
		}
		if toAdd > p.config.MaxAgents-agentCount {
			toAdd = p.config.MaxAgents - agentCount
		}
		for i := 0; i < toAdd; i++ {
			if err := p.addAgent(); err != nil {
				log.Printf("pool: scale-up failed: %v", err)
				break
			}
		}
		log.Printf("pool: scaled up by %d (queue=%d, agents=%d)", toAdd, queueLen, p.AgentCount())
		return
	}

	// Scale down: too many idle agents.
	if queueLen == 0 && agentCount > p.config.MinAgents {
		idleCount := 0
		p.mu.Lock()
		for _, a := range p.agents {
			if a.Status() == AgentStatusIdle {
				idleCount++
			}
		}
		p.mu.Unlock()

		// Remove excess idle agents, keeping minAgents.
		excess := idleCount - (agentCount - p.config.MinAgents)
		if excess > 0 {
			removed := 0
			for i := 0; i < excess; i++ {
				if p.RemoveAgent() {
					removed++
				} else {
					break
				}
			}
			if removed > 0 {
				log.Printf("pool: scaled down by %d (queue=%d, agents=%d)", removed, queueLen, p.AgentCount())
			}
		}
	}
}
