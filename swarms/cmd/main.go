package main

import (
        "encoding/json"
        "fmt"
        "log"
        "math/rand"
        "os"
        "os/signal"
        "strconv"
        "sync"
        "syscall"
        "time"

        "github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/config"
        "github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/ipc"
        "github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/swarm"
        nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

const (
        serviceName    = "swarm-manager"
        serviceVersion = "1.0.0"
)

// SwarmManager manages all active swarms and coordinates with the Rust core.
type SwarmManager struct {
        cfg  *config.Config
        ipc  *ipc.Client
        mu   sync.Mutex
        swarms map[string]swarmInterface
}

// swarmInterface is a minimal interface for managed swarms.
type swarmInterface interface {
        Start() error
        Stop()
        ID() string
        Info() nexus.SwarmInfo
        AgentCount() int
        AddAgent() error
        RemoveAgent() bool
}

func main() {
        log.SetFlags(log.LstdFlags | log.Lmicroseconds | log.Lshortfile)
        log.Printf("NEXUS Swarm Manager v%s starting...", serviceVersion)

        // Load configuration.
        cfg := config.Default()
        if err := cfg.Validate(); err != nil {
                log.Fatalf("invalid configuration: %v", err)
        }
        log.Printf("config: transport=%s addr=%s maxAgents=%d logLevel=%s",
                cfg.Transport, cfg.CoreAddr(), cfg.MaxAgents, cfg.LogLevel)

        // Create the IPC client.
        client := ipc.NewClient(cfg.Transport, cfg.CoreAddr())
        client.ReconnectInterval = cfg.ReconnectInterval

        mgr := &SwarmManager{
                cfg:    cfg,
                ipc:    client,
                swarms: make(map[string]swarmInterface),
        }

        // Set up IPC message handler for unsolicited messages from core.
        client.OnMessage = mgr.handleMessage
        client.OnDisconnect = func() {
                log.Printf("main: lost connection to core, will auto-reconnect")
        }

        // Connect to the Rust core.
        if err := client.Connect(); err != nil {
                log.Printf("main: failed to connect to core: %v (will retry in background)", err)
        }

        // Register with the core.
        go mgr.registerWithCore()

        // Start heartbeat goroutine.
        go mgr.heartbeatLoop()

        sigCh := make(chan os.Signal, 1)
        signal.Notify(sigCh, syscall.SIGINT, syscall.SIGTERM)

        // Wait for shutdown signal.
        sig := <-sigCh
        log.Printf("main: received signal %v, shutting down...", sig)

        // Deregister from core.
        mgr.deregisterFromCore()

        // Stop all swarms.
        mgr.mu.Lock()
        for id, sw := range mgr.swarms {
                log.Printf("main: stopping swarm %s", id)
                sw.Stop()
        }
        mgr.mu.Unlock()

        // Close IPC connection.
        if err := client.Close(); err != nil {
                log.Printf("main: error closing IPC: %v", err)
        }

        log.Printf("main: shutdown complete")
}

// registerWithCore sends a registration message to the Rust core.
func (mgr *SwarmManager) registerWithCore() {
        for attempt := 0; attempt < 10; attempt++ {
                if !mgr.ipc.IsConnected() {
                        time.Sleep(2 * time.Second)
                        continue
                }

                msg := &nexus.NexusMessage{
                        ID:        generateID("register"),
                        Source:    serviceName,
                        Target:    "core",
                        MsgType:   nexus.MessageTypeCommand,
                        Timestamp: time.Now().UnixMilli(),
                        Payload: map[string]interface{}{
                                "command": "register",
                                "params": map[string]interface{}{
                                        "serviceName":   serviceName,
                                        "version":       serviceVersion,
                                        "capabilities":  []string{"swarm_research", "swarm_scraping", "swarm_analysis", "swarm_custom"},
                                        "socketPath":    "/tmp/nexus/swarm.sock",
                                        "port":          7001,
                                },
                        },
                }

                resp, err := mgr.ipc.Request(msg, 10*time.Second)
                if err != nil {
                        log.Printf("main: registration attempt %d failed: %v", attempt+1, err)
                        time.Sleep(3 * time.Second)
                        continue
                }

                if registered, _ := resp.Payload["registered"].(bool); registered {
                        assignedID, _ := resp.Payload["assignedId"].(string)
                        log.Printf("main: registered with core (assignedId=%s)", assignedID)
                        return
                }

                errMsg, _ := resp.Payload["error"].(string)
                log.Printf("main: registration rejected: %s", errMsg)
                time.Sleep(5 * time.Second)
        }
        log.Printf("main: giving up on registration after 10 attempts")
}

// deregisterFromCore sends a deregistration message before shutdown.
func (mgr *SwarmManager) deregisterFromCore() {
        if !mgr.ipc.IsConnected() {
                return
        }

        msg := &nexus.NexusMessage{
                ID:        generateID("deregister"),
                Source:    serviceName,
                Target:    "core",
                MsgType:   nexus.MessageTypeCommand,
                Timestamp: time.Now().UnixMilli(),
                Payload: map[string]interface{}{
                        "command": "deregister",
                        "params": map[string]interface{}{
                                "serviceName": serviceName,
                        },
                },
        }

        if err := mgr.ipc.Send(msg); err != nil {
                log.Printf("main: failed to send deregister: %v", err)
        }
}

// heartbeatLoop sends periodic heartbeat messages to the core.
func (mgr *SwarmManager) heartbeatLoop() {
        ticker := time.NewTicker(mgr.cfg.HeartbeatInterval)
        defer ticker.Stop()

        for range ticker.C {
                if !mgr.ipc.IsConnected() {
                        continue
                }

                mgr.mu.Lock()
                activeSwarms := len(mgr.swarms)
                totalAgents := 0
                for _, sw := range mgr.swarms {
                        totalAgents += sw.AgentCount()
                }
                mgr.mu.Unlock()

                msg := &nexus.NexusMessage{
                        ID:        generateID("heartbeat"),
                        Source:    serviceName,
                        Target:    "core",
                        MsgType:   nexus.MessageTypeHeartbeat,
                        Timestamp: time.Now().UnixMilli(),
                        Payload: map[string]interface{}{
                                "service":  serviceName,
                                "status":   "healthy",
                                "timestamp": time.Now().UnixMilli(),
                                "activeSwarms": activeSwarms,
                                "totalAgents":  totalAgents,
                        },
                }

                if err := mgr.ipc.Send(msg); err != nil {
                        log.Printf("heartbeat: send failed: %v", err)
                }
        }
}

// handleMessage processes unsolicited messages from the core.
func (mgr *SwarmManager) handleMessage(msg *nexus.NexusMessage) {
        switch msg.MsgType {
        case nexus.MessageTypeCommand:
                mgr.handleCommand(msg)
        case nexus.MessageTypeTask:
                mgr.handleTask(msg)
        case nexus.MessageTypeQuery:
                mgr.handleQuery(msg)
        default:
                log.Printf("main: unhandled message type %s from %s", msg.MsgType, msg.Source)
        }
}

// handleCommand processes administrative commands from the core.
func (mgr *SwarmManager) handleCommand(msg *nexus.NexusMessage) {
        command, _ := msg.Payload["command"].(string)
        switch command {
        case "shutdown":
                log.Printf("main: received shutdown command from core")
                // Trigger graceful shutdown by sending SIGTERM to ourselves.
                p, _ := os.FindProcess(os.Getpid())
                _ = p.Signal(syscall.SIGTERM)

        case "reload_config":
                log.Printf("main: received reload_config command")
                mgr.cfg = config.Default()

        case "scale_swarm":
                mgr.handleScaleSwarm(msg)

        case "pause_agent", "resume_agent":
                log.Printf("main: %s command received (not yet implemented for swarm agents)", command)

        default:
                log.Printf("main: unknown command: %s", command)
        }
}

// handleScaleSwarm processes a scale_swarm command.
func (mgr *SwarmManager) handleScaleSwarm(msg *nexus.NexusMessage) {
        params, _ := msg.Payload["params"].(map[string]interface{})
        if params == nil {
                return
        }

        swarmID, _ := params["swarmId"].(string)
        targetCountF, _ := params["targetCount"].(float64)
        targetCount := int(targetCountF)

        mgr.mu.Lock()
        defer mgr.mu.Unlock()

        sw, ok := mgr.swarms[swarmID]
        if !ok {
                log.Printf("main: scale_swarm: swarm %s not found", swarmID)
                return
        }

        current := sw.AgentCount()
        if targetCount > current {
                for i := 0; i < targetCount-current; i++ {
                        if err := sw.AddAgent(); err != nil {
                                log.Printf("main: scale_swarm: add agent failed: %v", err)
                                break
                        }
                }
        } else if targetCount < current {
                for i := 0; i < current-targetCount; i++ {
                        sw.RemoveAgent()
                }
        }
        log.Printf("main: scaled swarm %s from %d to %d agents", swarmID, current, targetCount)
}

// handleTask processes a task routed from the core to the swarm manager.
func (mgr *SwarmManager) handleTask(msg *nexus.NexusMessage) {
        taskType, _ := msg.Payload["taskType"].(string)
        prompt, _ := msg.Payload["prompt"].(string)

        log.Printf("main: received task type=%s from %s", taskType, msg.Source)

        switch taskType {
        case "research":
                mgr.handleResearchTask(msg, prompt)
        case "scraping":
                mgr.handleScrapingTask(msg, prompt)
        case "analysis":
                mgr.handleAnalysisTask(msg, prompt)
        default:
                mgr.sendError(msg, "INVALID_REQUEST",
                        fmt.Sprintf("unknown task type: %s", taskType), false, 0)
        }
}

// handleResearchTask creates or reuses a research swarm to process the task.
func (mgr *SwarmManager) handleResearchTask(msg *nexus.NexusMessage, prompt string) {
        swarmID := "research-default"

        mgr.mu.Lock()
        sw, ok := mgr.swarms[swarmID]
        if !ok {
                // Create a new research swarm.
                rs, err := swarm.NewResearchSwarm(swarmID, mgr.cfg.DefaultAgents, mgr.cfg.MaxAgents, mgr.ipc)
                if err != nil {
                        mgr.mu.Unlock()
                        mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("create research swarm: %v", err), true, 5000)
                        return
                }
                if err := rs.Start(); err != nil {
                        mgr.mu.Unlock()
                        mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("start research swarm: %v", err), true, 5000)
                        return
                }
                mgr.swarms[swarmID] = rs
                sw = rs
        }
        mgr.mu.Unlock()

        task := swarm.ResearchTask{
                Query:      prompt,
                MaxResults: 10,
                Depth:      2,
        }

        if err := sw.(*swarm.ResearchSwarm).SubmitResearch(msg.ID, task); err != nil {
                mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("submit research task: %v", err), true, 3000)
        }
}

// handleScrapingTask creates or reuses a scraping swarm to process the task.
func (mgr *SwarmManager) handleScrapingTask(msg *nexus.NexusMessage, prompt string) {
        swarmID := "scraping-default"

        mgr.mu.Lock()
        sw, ok := mgr.swarms[swarmID]
        if !ok {
                ss, err := swarm.NewScrapingSwarm(swarmID, mgr.cfg.DefaultAgents, mgr.cfg.MaxAgents, mgr.ipc)
                if err != nil {
                        mgr.mu.Unlock()
                        mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("create scraping swarm: %v", err), true, 5000)
                        return
                }
                if err := ss.Start(); err != nil {
                        mgr.mu.Unlock()
                        mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("start scraping swarm: %v", err), true, 5000)
                        return
                }
                mgr.swarms[swarmID] = ss
                sw = ss
        }
        mgr.mu.Unlock()

        url, _ := msg.Payload["url"].(string)
        if url == "" {
                url = prompt
        }

        task := swarm.ScrapingTask{
                URL:          url,
                MaxDepth:     1,
                MaxPages:     50,
                StayOnDomain: true,
        }

        if err := sw.(*swarm.ScrapingSwarm).SubmitScraping(msg.ID, task); err != nil {
                mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("submit scraping task: %v", err), true, 3000)
        }
}

// handleAnalysisTask creates or reuses an analysis swarm to process the task.
func (mgr *SwarmManager) handleAnalysisTask(msg *nexus.NexusMessage, prompt string) {
        swarmID := "analysis-default"

        mgr.mu.Lock()
        sw, ok := mgr.swarms[swarmID]
        if !ok {
                as, err := swarm.NewAnalysisSwarm(swarmID, mgr.cfg.DefaultAgents, mgr.cfg.MaxAgents, mgr.ipc)
                if err != nil {
                        mgr.mu.Unlock()
                        mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("create analysis swarm: %v", err), true, 5000)
                        return
                }
                if err := as.Start(); err != nil {
                        mgr.mu.Unlock()
                        mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("start analysis swarm: %v", err), true, 5000)
                        return
                }
                mgr.swarms[swarmID] = as
                sw = as
        }
        mgr.mu.Unlock()

        data, _ := msg.Payload["data"].(string)
        if data == "" {
                data = prompt
        }

        analysisType, _ := msg.Payload["analysisType"].(string)
        if analysisType == "" {
                analysisType = "summary"
        }

        task := swarm.AnalysisTask{
                Data:         data,
                ChunkSize:    4000,
                AnalysisType: analysisType,
        }

        if err := sw.(*swarm.AnalysisSwarm).SubmitAnalysis(msg.ID, task); err != nil {
                mgr.sendError(msg, "AGENT_FAILED", fmt.Sprintf("submit analysis task: %v", err), true, 3000)
        }
}

// handleQuery processes read-only query messages.
func (mgr *SwarmManager) handleQuery(msg *nexus.NexusMessage) {
        query, _ := msg.Payload["query"].(string)

        switch query {
        case "get_swarms":
                mgr.handleGetSwarms(msg)
        case "get_agents":
                mgr.handleGetAgents(msg)
        default:
                mgr.sendError(msg, "INVALID_REQUEST", fmt.Sprintf("unknown query: %s", query), false, 0)
        }
}

// handleGetSwarms returns info about all active swarms.
func (mgr *SwarmManager) handleGetSwarms(msg *nexus.NexusMessage) {
        mgr.mu.Lock()
        infos := make([]nexus.SwarmInfo, 0, len(mgr.swarms))
        for _, sw := range mgr.swarms {
                infos = append(infos, sw.Info())
        }
        mgr.mu.Unlock()

        mgr.sendResult(msg, map[string]interface{}{
                "swarms": infos,
                "count":  len(infos),
        })
}

// handleGetAgents returns info about agents in all swarms.
func (mgr *SwarmManager) handleGetAgents(msg *nexus.NexusMessage) {
        mgr.mu.Lock()
        allAgents := make([]nexus.AgentInfo, 0)
        for _, sw := range mgr.swarms {
                // Only agent pools have the Status method; we collect from the pool.
                // For now, use the swarm's Info() for a summary.
                info := sw.Info()
                for i := 0; i < int(info.AgentCount); i++ {
                        allAgents = append(allAgents, nexus.AgentInfo{
                                AgentID:   fmt.Sprintf("%s-agent-%d", info.SwarmID, i),
                                AgentType: nexus.AgentTypeMicro,
                                Status:    nexus.AgentStatusIdle,
                        })
                }
        }
        mgr.mu.Unlock()

        mgr.sendResult(msg, map[string]interface{}{
                "agents": allAgents,
                "count":  len(allAgents),
        })
}

// ---------------------------------------------------------------------------
// Response helpers
// ---------------------------------------------------------------------------

func (mgr *SwarmManager) sendResult(original *nexus.NexusMessage, payload map[string]interface{}) {
        if !mgr.ipc.IsConnected() {
                return
        }
        msg := &nexus.NexusMessage{
                ID:            generateID("result"),
                Source:        serviceName,
                Target:        original.Source,
                MsgType:       nexus.MessageTypeResult,
                Payload:       payload,
                Timestamp:     time.Now().UnixMilli(),
                CorrelationID: original.ID,
        }
        if err := mgr.ipc.Send(msg); err != nil {
                log.Printf("main: failed to send result: %v", err)
        }
}

func (mgr *SwarmManager) sendError(original *nexus.NexusMessage, code, message string, retryable bool, retryAfterMs int) {
        if !mgr.ipc.IsConnected() {
                return
        }
        msg := &nexus.NexusMessage{
                ID:            generateID("error"),
                Source:        serviceName,
                Target:        original.Source,
                MsgType:       nexus.MessageTypeError,
                Payload: map[string]interface{}{
                        "code":          code,
                        "message":       message,
                        "retryable":     retryable,
                        "retryAfterMs":  retryAfterMs,
                },
                Timestamp:     time.Now().UnixMilli(),
                CorrelationID: original.ID,
        }
        if err := mgr.ipc.Send(msg); err != nil {
                log.Printf("main: failed to send error: %v", err)
        }
}

// generateID creates a unique message ID.
func generateID(prefix string) string {
        return fmt.Sprintf("%s-%d-%d-%d", prefix, os.Getpid(), time.Now().UnixMilli(), rand.Int63n(100000))
}

// marshalJSON is a convenience for debugging.
func marshalJSON(v interface{}) string {
        b, err := json.Marshal(v)
        if err != nil {
                return fmt.Sprintf("<marshal error: %v>", err)
        }
        return string(b)
}

// parseIntOrDefault parses a string as int, returning the default on failure.
func parseIntOrDefault(s string, def int) int {
        n, err := strconv.Atoi(s)
        if err != nil {
                return def
        }
        return n
}
