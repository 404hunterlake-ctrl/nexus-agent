package swarm

import (
	"context"
	"crypto/sha256"
	"fmt"
	"log"
	"strings"
	"sync"
	"time"

	"github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/agent"
	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// ResearchTask represents a research query submitted to the ResearchSwarm.
type ResearchTask struct {
	Query       string   `json:"query"`
	MaxResults  int      `json:"maxResults"`
	Depth       int      `json:"depth"`       // 1=shallow, 2=medium, 3=deep
	Keywords    []string `json:"keywords"`
	ContextHint string   `json:"contextHint"` // Optional context for the LLM
}

// ResearchResult represents the output of a research task.
type ResearchResult struct {
	Query   string              `json:"query"`
	Sources []ResearchSource    `json:"sources"`
	Summary string              `json:"summary"`
	Facts   []string            `json:"facts"`
	QueryID string              `json:"queryId"`
}

// ResearchSource is a single source found during research.
type ResearchSource struct {
	URL     string `json:"url"`
	Title   string `json:"title"`
	Snippet string `json:"snippet"`
	Score   float64 `json:"score"`
}

// ResearchSwarm performs parallel web research: each agent goroutine handles
// a research query by searching, extracting URLs, fetching content, and
// summarising results.
type ResearchSwarm struct {
	*Swarm
	ipc       IPCClient
	dedupMu   sync.Mutex
	dedup     map[string]bool // URL deduplication set
}

// IPCClient is the interface the swarm uses to send messages to the Rust core
// (and through it, to the Python AI layer for LLM calls).
type IPCClient interface {
	Send(msg *nexus.NexusMessage) error
	Request(msg *nexus.NexusMessage, timeout time.Duration) (*nexus.NexusMessage, error)
	IsConnected() bool
}

// NewResearchSwarm creates a ResearchSwarm with the specified agent count.
func NewResearchSwarm(id string, agentCount, maxAgents int, ipcClient IPCClient) (*ResearchSwarm, error) {
	rs := &ResearchSwarm{
		ipc:   ipcClient,
		dedup: make(map[string]bool),
	}

	cfg := SwarmConfig{
		ID:          id,
		SwarmType:   nexus.SwarmTypeResearch,
		AgentCount:  agentCount,
		MaxAgents:   maxAgents,
		AgentType:   nexus.AgentTypeMicro,
		TaskHandler: rs.researchHandler,
		TaskBufferSize:  500,
		ScaleUpThreshold: 20,
		IdleTimeout:      120 * time.Second,
	}

	sw, err := NewSwarm(cfg)
	if err != nil {
		return nil, fmt.Errorf("create research swarm: %w", err)
	}
	rs.Swarm = sw
	return rs, nil
}

// SubmitResearch adds a research query to the swarm.
func (rs *ResearchSwarm) SubmitResearch(taskID string, task ResearchTask) error {
	if task.MaxResults < 1 {
		task.MaxResults = 10
	}
	if task.Depth < 1 || task.Depth > 3 {
		task.Depth = 2
	}
	payload, err := encodePayload(task)
	if err != nil {
		return fmt.Errorf("encode research task: %w", err)
	}
	return rs.Submit(taskID, payload)
}

// SubmitResearchWithResult adds a research query and returns a channel for the result.
func (rs *ResearchSwarm) SubmitResearchWithResult(taskID string, task ResearchTask) (<-chan *agent.AgentResult, error) {
	if task.MaxResults < 1 {
		task.MaxResults = 10
	}
	if task.Depth < 1 || task.Depth > 3 {
		task.Depth = 2
	}
	payload, err := encodePayload(task)
	if err != nil {
		return nil, fmt.Errorf("encode research task: %w", err)
	}
	return rs.SubmitWithResult(taskID, payload)
}

// ---------------------------------------------------------------------------
// Research handler
// ---------------------------------------------------------------------------

func (rs *ResearchSwarm) researchHandler(ctx context.Context, taskPayload map[string]interface{}) (map[string]interface{}, error) {
	var task ResearchTask
	if err := decodePayload(taskPayload, &task); err != nil {
		return nil, fmt.Errorf("decode research task: %w", err)
	}

	log.Printf("research: processing query=%q depth=%d maxResults=%d", task.Query, task.Depth, task.MaxResults)

	result := &ResearchResult{
		Query:   task.Query,
		Sources: make([]ResearchSource, 0),
		Facts:   make([]string, 0),
		QueryID: taskPayload["taskId"].(string),
	}

	// Step 1: Web search — request the Rust core to perform a web search
	// via the Python AI layer.
	searchResults, err := rs.performWebSearch(ctx, task.Query, task.MaxResults)
	if err != nil {
		return nil, fmt.Errorf("web search: %w", err)
	}

	// Step 2: Extract and deduplicate URLs.
	urls := rs.extractAndDedupURLs(searchResults)
	if len(urls) == 0 {
		result.Summary = "No results found for the given query."
		return encodePayload(result)
	}

	// Step 3: Fetch content from each URL.
	contents := rs.fetchContents(ctx, urls, task.Depth)

	// Step 4: Summarise the aggregated content using LLM.
	summary, facts, err := rs.summariseContent(ctx, task.Query, contents)
	if err != nil {
		log.Printf("research: summarisation failed for query=%q: %v", task.Query, err)
		// Fallback: return raw content snippets.
		summary = rs.buildFallbackSummary(contents)
	}

	result.Summary = summary
	result.Facts = facts
	result.Sources = rs.rankSources(searchResults, contents)

	return encodePayload(result)
}

// performWebSearch requests a web search through the Rust core.
func (rs *ResearchSwarm) performWebSearch(ctx context.Context, query string, maxResults int) ([]map[string]interface{}, error) {
	if !rs.ipc.IsConnected() {
		// Return mock results when not connected to core.
		return rs.mockSearchResults(query), nil
	}

	msg := &nexus.NexusMessage{
		ID:        fmt.Sprintf("search-%x", sha256.Sum256([]byte(query+time.Now().String()))),
		Source:    "swarm-manager",
		Target:    "python-ai",
		MsgType:   nexus.MessageTypeTask,
		Timestamp: time.Now().UnixMilli(),
		Payload: map[string]interface{}{
			"taskType":   "research",
			"action":     "web_search",
			"query":      query,
			"maxResults": maxResults,
		},
	}

	resp, err := rs.ipc.Request(msg, 30*time.Second)
	if err != nil {
		return nil, fmt.Errorf("IPC request: %w", err)
	}

	// Extract results from response.
	if results, ok := resp.Payload["results"]; ok {
		if slice, ok := results.([]interface{}); ok {
			typed := make([]map[string]interface{}, 0, len(slice))
			for _, item := range slice {
				if m, ok := item.(map[string]interface{}); ok {
					typed = append(typed, m)
				}
			}
			return typed, nil
		}
	}
	return nil, fmt.Errorf("unexpected response payload format")
}

// extractAndDedupURLs pulls URLs from search results and deduplicates them.
func (rs *ResearchSwarm) extractAndDedupURLs(results []map[string]interface{}) []string {
	rs.dedupMu.Lock()
	defer rs.dedupMu.Unlock()

	var urls []string
	for _, r := range results {
		urlVal, ok := r["url"]
		if !ok {
			urlVal, ok = r["link"]
		}
		if ok {
			if urlStr, ok := urlVal.(string); ok && urlStr != "" {
				normalized := normalizeURL(urlStr)
				if !rs.dedup[normalized] {
					rs.dedup[normalized] = true
					urls = append(urls, urlStr)
				}
			}
		}
	}
	return urls
}

// fetchContents retrieves the content for each URL.
func (rs *ResearchSwarm) fetchContents(ctx context.Context, urls []string, depth int) []map[string]interface{} {
	contents := make([]map[string]interface{}, 0, len(urls))

	for _, url := range urls {
		select {
		case <-ctx.Done():
			return contents
		default:
		}

		if !rs.ipc.IsConnected() {
			// Mock content when not connected.
			contents = append(contents, map[string]interface{}{
				"url":     url,
				"title":   fmt.Sprintf("Result for %s", url),
				"content": fmt.Sprintf("Simulated content from %s", url),
			})
			continue
		}

		msg := &nexus.NexusMessage{
			ID:        fmt.Sprintf("fetch-%x", sha256.Sum256([]byte(url))),
			Source:    "swarm-manager",
			Target:    "python-ai",
			MsgType:   nexus.MessageTypeTask,
			Timestamp: time.Now().UnixMilli(),
			Payload: map[string]interface{}{
				"taskType": "scraping",
				"action":   "fetch_url",
				"url":      url,
				"depth":    depth,
			},
		}

		resp, err := rs.ipc.Request(msg, 15*time.Second)
		if err != nil {
			log.Printf("research: failed to fetch %s: %v", url, err)
			continue
		}

		if content, ok := resp.Payload["content"].(string); ok {
			contents = append(contents, map[string]interface{}{
				"url":     url,
				"title":   resp.Payload["title"],
				"content": content,
			})
		}
	}
	return contents
}

// summariseContent asks the LLM (via Python AI) to summarise research content.
func (rs *ResearchSwarm) summariseContent(ctx context.Context, query string, contents []map[string]interface{}) (string, []string, error) {
	// Build a combined text block from all content.
	var sb strings.Builder
	sb.WriteString(fmt.Sprintf("Research query: %s\n\n", query))
	for i, c := range contents {
		sb.WriteString(fmt.Sprintf("--- Source %d ---\n", i+1))
		if title, ok := c["title"].(string); ok {
			sb.WriteString(fmt.Sprintf("Title: %s\n", title))
		}
		if content, ok := c["content"].(string); ok {
			// Truncate very long content to stay within reasonable limits.
			if len(content) > 5000 {
				content = content[:5000] + "... [truncated]"
			}
			sb.WriteString(content)
			sb.WriteString("\n")
		}
	}

	if !rs.ipc.IsConnected() {
		return rs.localSummarise(query, contents)
	}

	msg := &nexus.NexusMessage{
		ID:        fmt.Sprintf("summarise-%x", sha256.Sum256([]byte(query))),
		Source:    "swarm-manager",
		Target:    "python-ai",
		MsgType:   nexus.MessageTypeTask,
		Timestamp: time.Now().UnixMilli(),
		Payload: map[string]interface{}{
			"taskType": "analysis",
			"action":   "summarise",
			"prompt":   sb.String(),
			"query":    query,
		},
	}

	resp, err := rs.ipc.Request(msg, 60*time.Second)
	if err != nil {
		return "", nil, fmt.Errorf("LLM summarise request: %w", err)
	}

	summary, _ := resp.Payload["summary"].(string)
	factsRaw, _ := resp.Payload["facts"].([]interface{})
	facts := make([]string, 0, len(factsRaw))
	for _, f := range factsRaw {
		if s, ok := f.(string); ok {
			facts = append(facts, s)
		}
	}

	return summary, facts, nil
}

// localSummarise generates a basic summary without LLM assistance.
func (rs *ResearchSwarm) localSummarise(query string, contents []map[string]interface{}) (string, []string, error) {
	summary := fmt.Sprintf("Research on \"%s\" yielded %d sources.", query, len(contents))
	facts := make([]string, 0)
	for _, c := range contents {
		if content, ok := c["content"].(string); ok && len(content) > 0 {
			// Take the first sentence as a fact.
			parts := strings.SplitN(content, ".", 2)
			if len(parts) > 0 && len(parts[0]) > 0 {
				facts = append(facts, parts[0]+".")
			}
		}
	}
	return summary, facts, nil
}

// buildFallbackSummary creates a summary from raw content when LLM fails.
func (rs *ResearchSwarm) buildFallbackSummary(contents []map[string]interface{}) string {
	var sb strings.Builder
	sb.WriteString(fmt.Sprintf("Found %d sources.\n", len(contents)))
	for i, c := range contents {
		if i >= 5 {
			sb.WriteString("... and more sources.\n")
			break
		}
		if title, ok := c["title"].(string); ok {
			sb.WriteString(fmt.Sprintf("- %s\n", title))
		} else if url, ok := c["url"].(string); ok {
			sb.WriteString(fmt.Sprintf("- %s\n", url))
		}
	}
	return sb.String()
}

// rankSources scores and sorts research sources.
func (rs *ResearchSwarm) rankSources(searchResults []map[string]interface{}, contents []map[string]interface{}) []ResearchSource {
	sources := make([]ResearchSource, 0, len(searchResults))
	for _, r := range searchResults {
		src := ResearchSource{}
		if url, ok := r["url"].(string); ok {
			src.URL = url
		} else if link, ok := r["link"].(string); ok {
			src.URL = link
		}
		if title, ok := r["title"].(string); ok {
			src.Title = title
		}
		if snippet, ok := r["snippet"].(string); ok {
			src.Snippet = snippet
		}
		// Score based on whether we successfully fetched content.
		src.Score = 0.5
		for _, c := range contents {
			if c["url"] == src.URL {
				src.Score = 1.0
				break
			}
		}
		sources = append(sources, src)
	}
	return sources
}

// mockSearchResults provides simulated search results for offline/testing use.
func (rs *ResearchSwarm) mockSearchResults(query string) []map[string]interface{} {
	return []map[string]interface{}{
		{
			"url":     fmt.Sprintf("https://example.com/search?q=%s", query),
			"title":   fmt.Sprintf("Example result for: %s", query),
			"snippet": fmt.Sprintf("This is a simulated search result for the query \"%s\".", query),
		},
		{
			"url":     fmt.Sprintf("https://docs.example.org/%s", query),
			"title":   fmt.Sprintf("Documentation: %s", query),
			"snippet": fmt.Sprintf("Official documentation about %s.", query),
		},
	}
}

// normalizeURL removes trailing slashes and fragments for dedup.
func normalizeURL(raw string) string {
	u := strings.TrimRight(raw, "/")
	if idx := strings.Index(u, "#"); idx >= 0 {
		u = u[:idx]
	}
	return u
}

// encodePayload is a helper to marshal a struct into map[string]interface{}.
func encodePayload(v interface{}) (map[string]interface{}, error) {
	return ipcEncodePayload(v)
}

// decodePayload is a helper to unmarshal map[string]interface{} into a struct.
func decodePayload(payload map[string]interface{}, target interface{}) error {
	return ipcDecodePayload(payload, target)
}
