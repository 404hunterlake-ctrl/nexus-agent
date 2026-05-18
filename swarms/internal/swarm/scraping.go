package swarm

import (
	"context"
	"fmt"
	"log"
	"strings"
	"sync"
	"time"

	"github.com/404hunterlake-ctrl/nexus-agent/swarms/internal/agent"
	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// ScrapingTask represents a URL to scrape with configuration.
type ScrapingTask struct {
	URL          string   `json:"url"`
	MaxDepth     int      `json:"maxDepth"`     // How many link hops to follow (0=just this URL)
	MaxPages     int      `json:"maxPages"`     // Upper bound on pages to scrape
	StayOnDomain bool     `json:"stayOnDomain"` // Only follow links on the same domain
	Excludes     []string `json:"excludes"`     // URL patterns to skip
}

// ScrapingResult is the output from scraping one or more pages.
type ScrapingResult struct {
	StartURL string         `json:"startUrl"`
	Pages    []ScrapedPage  `json:"pages"`
	Total    int            `json:"total"`
	Errors   int            `json:"errors"`
}

// ScrapedPage holds the result of scraping a single page.
type ScrapedPage struct {
	URL       string   `json:"url"`
	Title     string   `json:"title"`
	Content   string   `json:"content"`
	Links     []string `json:"links"`
	Timestamp string   `json:"timestamp"`
	Error     string   `json:"error,omitempty"`
}

// ScrapingSwarm performs concurrent web scraping with rate limiting per domain.
type ScrapingSwarm struct {
	*Swarm
	ipc      IPCClient
	rateMu   sync.Mutex
	lastSeen map[string]time.Time // domain → last request time
}

// NewScrapingSwarm creates a ScrapingSwarm with the specified agent count.
func NewScrapingSwarm(id string, agentCount, maxAgents int, ipcClient IPCClient) (*ScrapingSwarm, error) {
	ss := &ScrapingSwarm{
		ipc:      ipcClient,
		lastSeen: make(map[string]time.Time),
	}

	cfg := SwarmConfig{
		ID:          id,
		SwarmType:   nexus.SwarmTypeScraping,
		AgentCount:  agentCount,
		MaxAgents:   maxAgents,
		AgentType:   nexus.AgentTypeMicro,
		TaskHandler: ss.scrapingHandler,
		TaskBufferSize:  1000,
		ScaleUpThreshold: 50,
		IdleTimeout:      90 * time.Second,
	}

	sw, err := NewSwarm(cfg)
	if err != nil {
		return nil, fmt.Errorf("create scraping swarm: %w", err)
	}
	ss.Swarm = sw
	return ss, nil
}

// SubmitScraping adds a scraping task to the swarm.
func (ss *ScrapingSwarm) SubmitScraping(taskID string, task ScrapingTask) error {
	if task.MaxDepth < 0 {
		task.MaxDepth = 0
	}
	if task.MaxPages < 1 {
		task.MaxPages = 100
	}
	payload, err := encodePayload(task)
	if err != nil {
		return fmt.Errorf("encode scraping task: %w", err)
	}
	return ss.Submit(taskID, payload)
}

// SubmitScrapingWithResult adds a scraping task and returns a result channel.
func (ss *ScrapingSwarm) SubmitScrapingWithResult(taskID string, task ScrapingTask) (<-chan *agent.AgentResult, error) {
	if task.MaxDepth < 0 {
		task.MaxDepth = 0
	}
	if task.MaxPages < 1 {
		task.MaxPages = 100
	}
	payload, err := encodePayload(task)
	if err != nil {
		return nil, fmt.Errorf("encode scraping task: %w", err)
	}
	return ss.SubmitWithResult(taskID, payload)
}

// ---------------------------------------------------------------------------
// Scraping handler
// ---------------------------------------------------------------------------

func (ss *ScrapingSwarm) scrapingHandler(ctx context.Context, taskPayload map[string]interface{}) (map[string]interface{}, error) {
	var task ScrapingTask
	if err := decodePayload(taskPayload, &task); err != nil {
		return nil, fmt.Errorf("decode scraping task: %w", err)
	}

	log.Printf("scraping: processing url=%q maxDepth=%d maxPages=%d", task.URL, task.MaxDepth, task.MaxPages)

	result := &ScrapingResult{
		StartURL: task.URL,
		Pages:    make([]ScrapedPage, 0),
	}

	// BFS crawl with depth limit.
	visited := make(map[string]bool)
	queue := []scrapeQueueItem{{url: task.URL, depth: 0}}

	for len(queue) > 0 && len(result.Pages) < task.MaxPages {
		select {
		case <-ctx.Done():
			result.Total = len(result.Pages)
			return encodePayload(result)
		default:
		}

		item := queue[0]
		queue = queue[1:]

		if visited[item.url] {
			continue
		}
		if ss.shouldExclude(item.url, task.Excludes) {
			continue
		}
		visited[item.url] = true

		// Rate-limit per domain: wait if we've hit this domain recently.
		if err := ss.rateLimit(ctx, item.url); err != nil {
			// Context cancelled during rate-limit wait.
			result.Total = len(result.Pages)
			return encodePayload(result)
		}

		page, links := ss.scrapePage(ctx, item.url, task.StayOnDomain)
		result.Pages = append(result.Pages, page)
		if page.Error != "" {
			result.Errors++
		}

		// Enqueue discovered links if within depth.
		if item.depth < task.MaxDepth {
			for _, link := range links {
				if !visited[link] {
					if task.StayOnDomain && !sameDomain(task.URL, link) {
						continue
					}
					queue = append(queue, scrapeQueueItem{url: link, depth: item.depth + 1})
				}
			}
		}
	}

	result.Total = len(result.Pages)
	return encodePayload(result)
}

// scrapePage fetches and processes a single URL.
func (ss *ScrapingSwarm) scrapePage(ctx context.Context, url string, stayOnDomain bool) (ScrapedPage, []string) {
	page := ScrapedPage{
		URL:       url,
		Timestamp: time.Now().UTC().Format(time.RFC3339),
	}

	if !ss.ipc.IsConnected() {
		// Mock scrape when not connected to core.
		page.Title = fmt.Sprintf("Page at %s", url)
		page.Content = fmt.Sprintf("Simulated content from %s", url)
		page.Links = []string{
			url + "/about",
			url + "/docs",
		}
		return page, page.Links
	}

	msg := &nexus.NexusMessage{
		ID:        fmt.Sprintf("scrape-%d", time.Now().UnixNano()),
		Source:    "swarm-manager",
		Target:    "python-ai",
		MsgType:   nexus.MessageTypeTask,
		Timestamp: time.Now().UnixMilli(),
		Payload: map[string]interface{}{
			"taskType":    "scraping",
			"action":      "fetch_and_extract",
			"url":         url,
			"extractLinks": true,
		},
	}

	resp, err := ss.ipc.Request(msg, 20*time.Second)
	if err != nil {
		page.Error = fmt.Sprintf("fetch failed: %v", err)
		return page, nil
	}

	if title, ok := resp.Payload["title"].(string); ok {
		page.Title = title
	}
	if content, ok := resp.Payload["content"].(string); ok {
		page.Content = content
	}
	if errMsg, ok := resp.Payload["error"].(string); ok && errMsg != "" {
		page.Error = errMsg
	}

	// Extract links from response.
	var links []string
	if rawLinks, ok := resp.Payload["links"].([]interface{}); ok {
		for _, l := range rawLinks {
			if s, ok := l.(string); ok {
				links = append(links, s)
			}
		}
	}
	page.Links = links
	return page, links
}

// rateLimit enforces polite crawling by ensuring at least 1 second between
// requests to the same domain.
func (ss *ScrapingSwarm) rateLimit(ctx context.Context, url string) error {
	domain := extractDomain(url)
	if domain == "" {
		return nil
	}

	ss.rateMu.Lock()
	lastTime, exists := ss.lastSeen[domain]
	ss.rateMu.Unlock()

	if exists {
		elapsed := time.Since(lastTime)
		minDelay := 1 * time.Second
		if elapsed < minDelay {
			wait := minDelay - elapsed
			select {
			case <-time.After(wait):
			case <-ctx.Done():
				return ctx.Err()
			}
		}
	}

	ss.rateMu.Lock()
	ss.lastSeen[domain] = time.Now()
	ss.rateMu.Unlock()
	return nil
}

// shouldExclude checks if a URL matches any exclusion pattern.
func (ss *ScrapingSwarm) shouldExclude(url string, excludes []string) bool {
	for _, pattern := range excludes {
		if strings.Contains(url, pattern) {
			return true
		}
	}
	return false
}

// ---------------------------------------------------------------------------
// Helper types and functions
// ---------------------------------------------------------------------------

type scrapeQueueItem struct {
	url   string
	depth int
}

// extractDomain returns the hostname from a URL string.
func extractDomain(rawURL string) string {
	// Simple extraction: strip scheme, take first part before /.
	u := rawURL
	if strings.HasPrefix(u, "http://") {
		u = u[7:]
	} else if strings.HasPrefix(u, "https://") {
		u = u[8:]
	}
	if idx := strings.Index(u, "/"); idx >= 0 {
		u = u[:idx]
	}
	// Strip port.
	if idx := strings.Index(u, ":"); idx >= 0 {
		u = u[:idx]
	}
	return u
}

// sameDomain checks if two URLs share the same domain.
func sameDomain(url1, url2 string) bool {
	return extractDomain(url1) == extractDomain(url2)
}
