package swarm

import (
	"context"
	"fmt"
	"log"
	"strings"
	"time"

	"github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/agent"
	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// AnalysisTask represents a dataset or text to be analysed.
type AnalysisTask struct {
	Data      string   `json:"data"`      // The content to analyse
	ChunkSize int      `json:"chunkSize"` // Size of each chunk for parallel processing (chars)
	AnalysisType string `json:"analysisType"` // "summary", "sentiment", "keywords", "entities", "custom"
	CustomPrompt string `json:"customPrompt"` // For custom analysis type
	Keywords  []string `json:"keywords"`   // Keywords to extract / search for
}

// AnalysisResult is the output from parallel data analysis.
type AnalysisResult struct {
	AnalysisType string             `json:"analysisType"`
	Chunks       int                `json:"chunks"`
	Summary      string             `json:"summary"`
	Findings     []AnalysisFinding  `json:"findings"`
	Merged       string             `json:"merged"` // Merged chunk results
}

// AnalysisFinding is a single finding from the analysis.
type AnalysisFinding struct {
	Type    string  `json:"type"`    // "keyword", "entity", "pattern", "insight"
	Value   string  `json:"value"`
	Score   float64 `json:"score"`
	Source  string  `json:"source"`  // Which chunk produced this finding
}

// AnalysisSwarm processes data in parallel by splitting it into chunks,
// analysing each chunk independently, and merging results.
type AnalysisSwarm struct {
	*Swarm
	ipc IPCClient
}

// NewAnalysisSwarm creates an AnalysisSwarm with the specified agent count.
func NewAnalysisSwarm(id string, agentCount, maxAgents int, ipcClient IPCClient) (*AnalysisSwarm, error) {
	as := &AnalysisSwarm{
		ipc: ipcClient,
	}

	cfg := SwarmConfig{
		ID:          id,
		SwarmType:   nexus.SwarmTypeAnalysis,
		AgentCount:  agentCount,
		MaxAgents:   maxAgents,
		AgentType:   nexus.AgentTypeDataAnalyst,
		TaskHandler: as.analysisHandler,
		TaskBufferSize:  500,
		ScaleUpThreshold: 30,
		IdleTimeout:      120 * time.Second,
	}

	sw, err := NewSwarm(cfg)
	if err != nil {
		return nil, fmt.Errorf("create analysis swarm: %w", err)
	}
	as.Swarm = sw
	return as, nil
}

// SubmitAnalysis adds an analysis task to the swarm.
func (as *AnalysisSwarm) SubmitAnalysis(taskID string, task AnalysisTask) error {
	if task.ChunkSize < 1 {
		task.ChunkSize = 4000
	}
	if task.AnalysisType == "" {
		task.AnalysisType = "summary"
	}
	payload, err := encodePayload(task)
	if err != nil {
		return fmt.Errorf("encode analysis task: %w", err)
	}
	return as.Submit(taskID, payload)
}

// SubmitAnalysisWithResult adds an analysis task and returns a result channel.
func (as *AnalysisSwarm) SubmitAnalysisWithResult(taskID string, task AnalysisTask) (<-chan *agent.AgentResult, error) {
	if task.ChunkSize < 1 {
		task.ChunkSize = 4000
	}
	if task.AnalysisType == "" {
		task.AnalysisType = "summary"
	}
	payload, err := encodePayload(task)
	if err != nil {
		return nil, fmt.Errorf("encode analysis task: %w", err)
	}
	return as.SubmitWithResult(taskID, payload)
}

// ---------------------------------------------------------------------------
// Analysis handler
// ---------------------------------------------------------------------------

func (as *AnalysisSwarm) analysisHandler(ctx context.Context, taskPayload map[string]interface{}) (map[string]interface{}, error) {
	var task AnalysisTask
	if err := decodePayload(taskPayload, &task); err != nil {
		return nil, fmt.Errorf("decode analysis task: %w", err)
	}

	log.Printf("analysis: processing data (%d bytes, chunkSize=%d, type=%s)",
		len(task.Data), task.ChunkSize, task.AnalysisType)

	// Split data into chunks.
	chunks := as.chunkData(task.Data, task.ChunkSize)
	if len(chunks) == 0 {
		return nil, fmt.Errorf("no data to analyse")
	}

	// Process each chunk in parallel using sub-tasks within this goroutine.
	// Since the swarm already distributes tasks across agents, we process
	// chunks sequentially within a single agent, but the swarm parallelises
	// multiple analysis tasks across its agent pool.
	//
	// For finer-grained parallelism, each chunk could be submitted as a
	// separate swarm task, but that adds coordination complexity. The
	// current design is simpler and still benefits from swarm-level
	// parallelism when multiple analyses run concurrently.

	findings := make([]AnalysisFinding, 0)
	var chunkResults []string

	for i, chunk := range chunks {
		select {
		case <-ctx.Done():
			break
		default:
		}

		result, chunkFindings, err := as.analyseChunk(ctx, i, chunk, task)
		if err != nil {
			log.Printf("analysis: chunk %d failed: %v", i, err)
			continue
		}
		chunkResults = append(chunkResults, result)
		findings = append(findings, chunkFindings...)
	}

	// Merge chunk results.
	merged := as.mergeResults(chunkResults, task.AnalysisType)

	// Generate an overall summary.
	summary := as.generateSummary(merged, task.AnalysisType, len(chunks))

	result := &AnalysisResult{
		AnalysisType: task.AnalysisType,
		Chunks:       len(chunks),
		Summary:      summary,
		Findings:     as.deduplicateFindings(findings),
		Merged:       merged,
	}

	return encodePayload(result)
}

// chunkData splits the input data into chunks of approximately chunkSize characters,
// breaking at sentence boundaries where possible.
func (as *AnalysisSwarm) chunkData(data string, chunkSize int) []string {
	if len(data) <= chunkSize {
		return []string{data}
	}

	var chunks []string
	remaining := data

	for len(remaining) > 0 {
		if len(remaining) <= chunkSize {
			chunks = append(chunks, remaining)
			break
		}

		// Find a sentence boundary near the chunk size.
		splitPoint := chunkSize
		for i := chunkSize; i > chunkSize/2 && i < len(remaining); i-- {
			if remaining[i-1] == '.' || remaining[i-1] == '!' || remaining[i-1] == '?' {
				splitPoint = i
				break
			}
			if remaining[i-1] == '\n' {
				splitPoint = i
				break
			}
		}

		chunks = append(chunks, remaining[:splitPoint])
		remaining = remaining[splitPoint:]
	}

	return chunks
}

// analyseChunk processes a single data chunk and returns results + findings.
func (as *AnalysisSwarm) analyseChunk(ctx context.Context, chunkIndex int, chunk string, task AnalysisTask) (string, []AnalysisFinding, error) {
	if !as.ipc.IsConnected() {
		return as.localAnalyseChunk(chunkIndex, chunk, task)
	}

	// Build the prompt based on analysis type.
	prompt := as.buildAnalysisPrompt(chunk, task)

	msg := &nexus.NexusMessage{
		ID:        fmt.Sprintf("analyse-%d-%d", chunkIndex, time.Now().UnixNano()),
		Source:    "swarm-manager",
		Target:    "python-ai",
		MsgType:   nexus.MessageTypeTask,
		Timestamp: time.Now().UnixMilli(),
		Payload: map[string]interface{}{
			"taskType":     "analysis",
			"action":       "analyse_chunk",
			"prompt":       prompt,
			"analysisType": task.AnalysisType,
			"chunkIndex":   chunkIndex,
		},
	}

	resp, err := as.ipc.Request(msg, 60*time.Second)
	if err != nil {
		return "", nil, fmt.Errorf("LLM analyse request: %w", err)
	}

	result, _ := resp.Payload["result"].(string)
	findings := extractFindings(resp.Payload, chunkIndex)

	return result, findings, nil
}

// localAnalyseChunk performs basic analysis without LLM.
func (as *AnalysisSwarm) localAnalyseChunk(chunkIndex int, chunk string, task AnalysisTask) (string, []AnalysisFinding, error) {
	findings := make([]AnalysisFinding, 0)

	// Keyword search.
	for _, kw := range task.Keywords {
		count := strings.Count(strings.ToLower(chunk), strings.ToLower(kw))
		if count > 0 {
			findings = append(findings, AnalysisFinding{
				Type:   "keyword",
				Value:  kw,
				Score:  float64(count) / float64(len(chunk)) * 1000,
				Source: fmt.Sprintf("chunk-%d", chunkIndex),
			})
		}
	}

	result := fmt.Sprintf("Chunk %d: %d characters analysed, %d keyword matches",
		chunkIndex, len(chunk), len(findings))

	return result, findings, nil
}

// buildAnalysisPrompt creates an LLM prompt for chunk analysis.
func (as *AnalysisSwarm) buildAnalysisPrompt(chunk string, task AnalysisTask) string {
	switch task.AnalysisType {
	case "summary":
		return fmt.Sprintf("Summarise the following text concisely:\n\n%s", chunk)
	case "sentiment":
		return fmt.Sprintf("Analyse the sentiment of the following text (positive/negative/neutral with confidence):\n\n%s", chunk)
	case "keywords":
		return fmt.Sprintf("Extract the key terms and phrases from the following text:\n\n%s", chunk)
	case "entities":
		return fmt.Sprintf("Identify named entities (people, organisations, locations, dates) in the following text:\n\n%s", chunk)
	case "custom":
		if task.CustomPrompt != "" {
			return fmt.Sprintf("%s\n\n%s", task.CustomPrompt, chunk)
		}
		return fmt.Sprintf("Analyse the following text:\n\n%s", chunk)
	default:
		return fmt.Sprintf("Analyse the following text:\n\n%s", chunk)
	}
}

// mergeResults combines chunk-level results into a single string.
func (as *AnalysisSwarm) mergeResults(results []string, analysisType string) string {
	if len(results) == 0 {
		return ""
	}
	if len(results) == 1 {
		return results[0]
	}

	var sb strings.Builder
	sb.WriteString(fmt.Sprintf("Combined analysis (%d chunks, type=%s):\n\n", len(results), analysisType))
	for i, r := range results {
		sb.WriteString(fmt.Sprintf("[Chunk %d] %s\n", i+1, r))
	}
	return sb.String()
}

// generateSummary creates an overall summary from merged results.
func (as *AnalysisSwarm) generateSummary(merged, analysisType string, chunkCount int) string {
	if merged == "" {
		return "No results produced."
	}
	return fmt.Sprintf("Analysis of %d chunks (%s): %s", chunkCount, analysisType, merged)
}

// deduplicateFindings removes duplicate findings keeping the highest score.
func (as *AnalysisSwarm) deduplicateFindings(findings []AnalysisFinding) []AnalysisFinding {
	seen := make(map[string]AnalysisFinding)
	for _, f := range findings {
		key := f.Type + ":" + f.Value
		if existing, ok := seen[key]; !ok || f.Score > existing.Score {
			seen[key] = f
		}
	}
	result := make([]AnalysisFinding, 0, len(seen))
	for _, f := range seen {
		result = append(result, f)
	}
	return result
}

// extractFindings parses findings from an IPC response payload.
func extractFindings(payload map[string]interface{}, chunkIndex int) []AnalysisFinding {
	findings := make([]AnalysisFinding, 0)

	rawFindings, ok := payload["findings"]
	if !ok {
		return findings
	}

	switch v := rawFindings.(type) {
	case []interface{}:
		for _, item := range v {
			if m, ok := item.(map[string]interface{}); ok {
				f := AnalysisFinding{
					Source: fmt.Sprintf("chunk-%d", chunkIndex),
				}
				if t, ok := m["type"].(string); ok {
					f.Type = t
				}
				if val, ok := m["value"].(string); ok {
					f.Value = val
				}
				if s, ok := m["score"].(float64); ok {
					f.Score = s
				}
				findings = append(findings, f)
			}
		}
	}

	return findings
}
