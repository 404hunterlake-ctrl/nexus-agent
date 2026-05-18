package ipc

import (
	"context"
	"fmt"
	"log"
	"net"
	"os"
	"sync"
	"sync/atomic"
	"time"

	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// Client is a Unix domain socket (or TCP) client that communicates with the
// NEXUS Rust core using the length-prefixed JSON protocol.
type Client struct {
	addr      string
	transport string

	mu       sync.Mutex
	conn     net.Conn
	connected atomic.Bool

	// outgoing correlation ID → pending response
	pending   map[string]chan *nexus.NexusMessage
	pendingMu sync.RWMutex

	// Incoming messages that are NOT correlated (e.g. commands from core).
	OnMessage func(msg *nexus.NexusMessage)

	// OnDisconnect is called when the connection drops.
	OnDisconnect func()

	// ReconnectInterval controls how long to wait between reconnection attempts.
	ReconnectInterval time.Duration

	sendMu sync.Mutex // serialise writes on the connection

	ctx    context.Context
	cancel context.CancelFunc
	wg     sync.WaitGroup

	msgSeq atomic.Uint64
}

// NewClient creates a new IPC client. The addr is either a Unix socket path
// or a "host:port" string depending on transport.
func NewClient(transport, addr string) *Client {
	ctx, cancel := context.WithCancel(context.Background())
	return &Client{
		addr:              addr,
		transport:         transport,
		pending:           make(map[string]chan *nexus.NexusMessage),
		ReconnectInterval: 5 * time.Second,
		ctx:               ctx,
		cancel:            cancel,
	}
}

// Connect dials the core and starts the read loop. It will auto-reconnect
// on disconnect until the client is closed.
func (c *Client) Connect() error {
	return c.dial()
}

// Close shuts down the client, cancelling all pending requests.
func (c *Client) Close() error {
	c.cancel()
	c.wg.Wait()

	c.mu.Lock()
	defer c.mu.Unlock()
	if c.conn != nil {
		err := c.conn.Close()
		c.conn = nil
		c.connected.Store(false)
		return err
	}
	return nil
}

// IsConnected returns whether the client currently has an active connection.
func (c *Client) IsConnected() bool {
	return c.connected.Load()
}

// Send sends a NexusMessage and does NOT wait for a response.
// It returns an error if the message cannot be sent.
func (c *Client) Send(msg *nexus.NexusMessage) error {
	c.sendMu.Lock()
	defer c.sendMu.Unlock()

	c.mu.Lock()
	conn := c.conn
	c.mu.Unlock()

	if conn == nil {
		return fmt.Errorf("not connected")
	}

	frame, err := EncodeMessage(msg)
	if err != nil {
		return fmt.Errorf("encode message: %w", err)
	}
	if _, err := conn.Write(frame); err != nil {
		return fmt.Errorf("write frame: %w", err)
	}
	return nil
}

// Request sends a NexusMessage and waits for a correlated response.
// The caller should set msg.CorrelationID before calling if they want
// to correlate with a specific request; otherwise a new ID is generated.
func (c *Client) Request(msg *nexus.NexusMessage, timeout time.Duration) (*nexus.NexusMessage, error) {
	correlationID := msg.CorrelationID
	if correlationID == "" {
		correlationID = fmt.Sprintf("req-%d-%d", os.Getpid(), c.msgSeq.Add(1))
		msg.CorrelationID = correlationID
	}

	// Register a pending response channel.
	respCh := make(chan *nexus.NexusMessage, 1)
	c.pendingMu.Lock()
	c.pending[correlationID] = respCh
	c.pendingMu.Unlock()

	defer func() {
		c.pendingMu.Lock()
		delete(c.pending, correlationID)
		c.pendingMu.Unlock()
	}()

	if err := c.Send(msg); err != nil {
		return nil, fmt.Errorf("send request: %w", err)
	}

	select {
	case resp := <-respCh:
		return resp, nil
	case <-time.After(timeout):
		return nil, fmt.Errorf("request timed out after %v (correlationId=%s)", timeout, correlationID)
	case <-c.ctx.Done():
		return nil, fmt.Errorf("client closed while waiting for response")
	}
}

// ---------------------------------------------------------------------------
// Internal
// ---------------------------------------------------------------------------

func (c *Client) dial() error {
	var conn net.Conn
	var err error

	switch c.transport {
	case "unix":
		conn, err = net.DialTimeout("unix", c.addr, 10*time.Second)
	case "tcp":
		conn, err = net.DialTimeout("tcp", c.addr, 10*time.Second)
	default:
		return fmt.Errorf("unsupported transport: %s", c.transport)
	}
	if err != nil {
		return fmt.Errorf("dial %s %s: %w", c.transport, c.addr, err)
	}

	c.mu.Lock()
	c.conn = conn
	c.mu.Unlock()
	c.connected.Store(true)

	log.Printf("ipc: connected to %s (%s)", c.addr, c.transport)

	// Start the read loop.
	c.wg.Add(1)
	go c.readLoop(conn)

	return nil
}

func (c *Client) readLoop(conn net.Conn) {
	defer c.wg.Done()

	for {
		select {
		case <-c.ctx.Done():
			return
		default:
		}

		msg, err := DecodeMessage(conn)
		if err != nil {
			c.mu.Lock()
			stillSame := c.conn == conn
			c.mu.Unlock()

			if stillSame {
				// Connection lost — trigger reconnect.
				c.handleDisconnect(conn)
			}
			return
		}

		c.dispatch(msg)
	}
}

func (c *Client) dispatch(msg *nexus.NexusMessage) {
	// Check for correlated response.
	if msg.CorrelationID != "" {
		c.pendingMu.RLock()
		ch, ok := c.pending[msg.CorrelationID]
		c.pendingMu.RUnlock()

		if ok {
			select {
			case ch <- msg:
			default:
				log.Printf("ipc: dropped response for correlationId=%s (channel full)", msg.CorrelationID)
			}
			return
		}
	}

	// Uncorrelated message — deliver to callback.
	if c.OnMessage != nil {
		c.OnMessage(msg)
	}
}

func (c *Client) handleDisconnect(stale net.Conn) {
	c.mu.Lock()
	if c.conn == stale {
		c.conn.Close()
		c.conn = nil
	}
	c.mu.Unlock()
	c.connected.Store(false)

	log.Printf("ipc: disconnected from %s", c.addr)

	if c.OnDisconnect != nil {
		c.OnDisconnect()
	}

	// Attempt reconnection in the background.
	c.wg.Add(1)
	go func() {
		defer c.wg.Done()
		c.reconnectLoop()
	}()
}

func (c *Client) reconnectLoop() {
	for {
		select {
		case <-c.ctx.Done():
			return
		default:
		}

		log.Printf("ipc: attempting reconnect to %s (%s)...", c.addr, c.transport)
		if err := c.dial(); err != nil {
			log.Printf("ipc: reconnect failed: %v", err)
			select {
			case <-time.After(c.ReconnectInterval):
			case <-c.ctx.Done():
				return
			}
			continue
		}
		return // successfully reconnected
	}
}
