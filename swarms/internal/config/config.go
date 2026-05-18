// Package config provides configuration management for the NEXUS swarm layer.
// Configuration is read from environment variables with sensible defaults
// aligned with the NEXUS protocol specification.
package config

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

// Config holds all configuration for the swarm service.
type Config struct {
	// SocketPath is the Unix domain socket path for connecting to the Rust core.
	SocketPath string

	// CoreHost is the TCP host of the Rust core (used when transport is tcp).
	CoreHost string

	// CorePort is the TCP port of the Rust core.
	CorePort int

	// Transport selects the transport mode: "unix" or "tcp".
	Transport string

	// MaxAgents is the maximum number of concurrent agents across all swarms.
	MaxAgents int

	// DefaultAgents is the default number of agents when creating a new swarm.
	DefaultAgents int

	// LogLevel controls verbosity: "trace", "debug", "info", "warn", "error".
	LogLevel string

	// HeartbeatInterval is how often to send heartbeat messages to the core.
	HeartbeatInterval time.Duration

	// MaxPayloadBytes is the maximum message payload size in bytes (default 16 MiB).
	MaxPayloadBytes int

	// ServiceName identifies this service in the NEXUS protocol.
	ServiceName string

	// ReconnectInterval is how long to wait between reconnection attempts.
	ReconnectInterval time.Duration

	// TLSEnabled indicates whether TLS should be used for TCP connections.
	TLSEnabled bool

	// TLSCAPath is the path to the CA certificate for mTLS.
	TLSCAPath string

	// TLSCertPath is the path to this service's certificate.
	TLSCertPath string

	// TLSKeyPath is the path to this service's private key.
	TLSKeyPath string
}

// Default returns a Config populated with production-ready defaults
// matching the NEXUS protocol specification.
func Default() *Config {
	return &Config{
		SocketPath:        getEnv("NEXUS_SOCKET_PATH", "/tmp/nexus/core.sock"),
		CoreHost:          getEnv("NEXUS_CORE_HOST", "127.0.0.1"),
		CorePort:          getEnvInt("NEXUS_CORE_PORT", 7000),
		Transport:         getEnv("NEXUS_TRANSPORT", "unix"),
		MaxAgents:         getEnvInt("NEXUS_MAX_AGENTS", 100),
		DefaultAgents:     getEnvInt("NEXUS_DEFAULT_AGENTS", 5),
		LogLevel:          getEnv("NEXUS_LOG_LEVEL", "info"),
		HeartbeatInterval: getEnvDuration("NEXUS_HEARTBEAT_MS", 30000),
		MaxPayloadBytes:   getEnvInt("NEXUS_MAX_PAYLOAD_MB", 16) * 1024 * 1024,
		ServiceName:       "swarm-manager",
		ReconnectInterval: 5 * time.Second,
		TLSEnabled:        getEnvBool("NEXUS_TLS_ENABLED", false),
		TLSCAPath:         getEnv("NEXUS_TLS_CA_PATH", "/etc/nexus/ca.pem"),
		TLSCertPath:       getEnv("NEXUS_TLS_CERT_PATH", "/etc/nexus/service.pem"),
		TLSKeyPath:        getEnv("NEXUS_TLS_KEY_PATH", "/etc/nexus/service.key"),
	}
}

// Validate checks the configuration for errors and returns the first one found.
func (c *Config) Validate() error {
	if c.Transport != "unix" && c.Transport != "tcp" {
		return fmt.Errorf("invalid transport %q: must be \"unix\" or \"tcp\"", c.Transport)
	}
	if c.MaxAgents < 1 {
		return fmt.Errorf("max agents must be at least 1, got %d", c.MaxAgents)
	}
	if c.DefaultAgents < 1 {
		return fmt.Errorf("default agents must be at least 1, got %d", c.DefaultAgents)
	}
	if c.DefaultAgents > c.MaxAgents {
		return fmt.Errorf("default agents (%d) cannot exceed max agents (%d)", c.DefaultAgents, c.MaxAgents)
	}
	if c.HeartbeatInterval < time.Second {
		return fmt.Errorf("heartbeat interval too short: %v", c.HeartbeatInterval)
	}
	if c.MaxPayloadBytes < 1024 {
		return fmt.Errorf("max payload size too small: %d bytes", c.MaxPayloadBytes)
	}
	if c.TLSEnabled {
		if c.TLSCAPath == "" {
			return fmt.Errorf("TLS enabled but NEXUS_TLS_CA_PATH not set")
		}
		if c.TLSCertPath == "" {
			return fmt.Errorf("TLS enabled but NEXUS_TLS_CERT_PATH not set")
		}
		if c.TLSKeyPath == "" {
			return fmt.Errorf("TLS enabled but NEXUS_TLS_KEY_PATH not set")
		}
	}
	return nil
}

// CoreAddr returns the address string for connecting to the Rust core,
// depending on the configured transport.
func (c *Config) CoreAddr() string {
	switch c.Transport {
	case "unix":
		return c.SocketPath
	case "tcp":
		return fmt.Sprintf("%s:%d", c.CoreHost, c.CorePort)
	default:
		return c.SocketPath
	}
}

// IsUnixTransport returns true if the transport is Unix domain sockets.
func (c *Config) IsUnixTransport() bool {
	return c.Transport == "unix"
}

// ---------------------------------------------------------------------------
// Environment variable helpers
// ---------------------------------------------------------------------------

func getEnv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func getEnvInt(key string, fallback int) int {
	raw := os.Getenv(key)
	if raw == "" {
		return fallback
	}
	v, err := strconv.Atoi(raw)
	if err != nil {
		fmt.Fprintf(os.Stderr, "config: invalid int for %s=%q: %v\n", key, raw, err)
		return fallback
	}
	return v
}

func getEnvBool(key string, fallback bool) bool {
	raw := os.Getenv(key)
	if raw == "" {
		return fallback
	}
	v, err := strconv.ParseBool(raw)
	if err != nil {
		fmt.Fprintf(os.Stderr, "config: invalid bool for %s=%q: %v\n", key, raw, err)
		return fallback
	}
	return v
}

func getEnvDuration(key string, fallbackMs int) time.Duration {
	raw := os.Getenv(key)
	if raw == "" {
		return time.Duration(fallbackMs) * time.Millisecond
	}
	ms, err := strconv.Atoi(raw)
	if err != nil {
		fmt.Fprintf(os.Stderr, "config: invalid duration for %s=%q: %v\n", key, raw, err)
		return time.Duration(fallbackMs) * time.Millisecond
	}
	return time.Duration(ms) * time.Millisecond
}
