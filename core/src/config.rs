// =============================================================================
// NEXUS Core — Configuration
// =============================================================================
// Loads configuration from environment variables with sensible defaults.
// Supports .env-style configuration through explicit env var reading.

use std::env;

/// Top-level configuration for the NEXUS Core service.
#[derive(Debug, Clone)]
pub struct AppConfig {
    pub server: ServerConfig,
    pub database: DatabaseConfig,
    pub vault: VaultConfig,
    pub jwt: JwtConfig,
    pub ipc: IpcConfig,
    pub storage: StorageConfig,
    pub security: SecurityConfig,
}

#[derive(Debug, Clone)]
pub struct ServerConfig {
    /// Host to bind the HTTP server to
    pub host: String,
    /// Port for the HTTP server
    pub port: u16,
    /// Allowed CORS origins (comma-separated)
    pub cors_origins: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct DatabaseConfig {
    /// SQLite database file path
    pub url: String,
    /// Maximum number of connections in the pool
    pub max_connections: u32,
}

#[derive(Debug, Clone)]
pub struct VaultConfig {
    /// Master encryption key (32 bytes, hex-encoded). REQUIRED — panics if not set.
    pub encryption_key_hex: String,
    /// Whether to auto-detect API keys in inputs
    pub auto_detect_keys: bool,
}

#[derive(Debug, Clone)]
pub struct JwtConfig {
    /// Secret key for signing JWT tokens
    pub secret: String,
    /// Token expiration time in seconds
    pub expiration_secs: u64,
    /// Token issuer claim
    pub issuer: String,
}

#[derive(Debug, Clone)]
pub struct IpcConfig {
    /// Unix domain socket path for IPC
    pub socket_path: String,
}

#[derive(Debug, Clone)]
pub struct StorageConfig {
    /// Root directory for the AI Storage Drive
    pub root_dir: String,
    /// Maximum file size in bytes (default 100 MB)
    pub max_file_size: u64,
}

#[derive(Debug, Clone)]
pub struct SecurityConfig {
    /// Minimum trust score required for auto-execution
    pub auto_execute_threshold: u32,
    /// Starting trust score for new action categories
    pub initial_trust_score: u32,
    /// Trust score increase on successful execution
    pub trust_gain: u32,
    /// Trust score decrease on failed execution
    pub trust_loss: u32,
    /// Whether sandboxing is enabled
    pub sandbox_enabled: bool,
}

impl AppConfig {
    /// Load configuration from environment variables with defaults.
    pub fn from_env() -> Self {
        Self {
            server: ServerConfig {
                host: env::var("NEXUS_HOST").unwrap_or_else(|_| "0.0.0.0".to_string()),
                port: env::var("NEXUS_PORT")
                    .ok()
                    .and_then(|p| p.parse().ok())
                    .unwrap_or(8080),
                cors_origins: env::var("NEXUS_CORS_ORIGINS")
                    .unwrap_or_else(|_| "*".to_string())
                    .split(',')
                    .map(|s| s.trim().to_string())
                    .collect(),
            },
            database: DatabaseConfig {
                url: env::var("NEXUS_DB_URL")
                    .unwrap_or_else(|_| "sqlite:nexus_core.db".to_string()),
                max_connections: env::var("NEXUS_DB_MAX_CONNS")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(10),
            },
            vault: VaultConfig {
                encryption_key_hex: env::var("NEXUS_VAULT_KEY")
                    .unwrap_or_else(|_| {
                        eprintln!("FATAL: NEXUS_VAULT_KEY environment variable is not set.");
                        eprintln!("       The vault key is required to encrypt/decrypt stored secrets.");
                        eprintln!("       Without a persistent key, encrypted data becomes unreadable after restart.");
                        eprintln!("       Generate one with: openssl rand -hex 32");
                        panic!("NEXUS_VAULT_KEY must be set. Generate with: openssl rand -hex 32");
                    }),
                auto_detect_keys: env::var("NEXUS_VAULT_AUTO_DETECT")
                    .ok()
                    .map(|v| v == "true" || v == "1")
                    .unwrap_or(true),
            },
            jwt: JwtConfig {
                // NEXUS_JWT_SECRET is REQUIRED for production.
                // Using a hardcoded default is a critical security vulnerability.
                secret: env::var("NEXUS_JWT_SECRET")
                    .unwrap_or_else(|_| {
                        eprintln!("FATAL: NEXUS_JWT_SECRET environment variable is not set.");
                        eprintln!("       A JWT secret is required to sign authentication tokens.");
                        eprintln!("       Generate one with: openssl rand -hex 32");
                        panic!("NEXUS_JWT_SECRET must be set for production. Generate with: openssl rand -hex 32");
                    }),
                expiration_secs: env::var("NEXUS_JWT_EXPIRY")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(86400),
                issuer: env::var("NEXUS_JWT_ISSUER")
                    .unwrap_or_else(|_| "nexus-core".to_string()),
            },
            ipc: IpcConfig {
                socket_path: env::var("NEXUS_IPC_SOCKET")
                    .unwrap_or_else(|_| "/tmp/nexus_core.sock".to_string()),
            },
            storage: StorageConfig {
                root_dir: env::var("NEXUS_STORAGE_ROOT")
                    .unwrap_or_else(|_| "./nexus_storage".to_string()),
                max_file_size: env::var("NEXUS_STORAGE_MAX_FILE_SIZE")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(104_857_600), // 100 MB
            },
            security: SecurityConfig {
                auto_execute_threshold: env::var("NEXUS_AUTO_EXECUTE_THRESHOLD")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(80),
                initial_trust_score: env::var("NEXUS_INITIAL_TRUST_SCORE")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(30),
                trust_gain: env::var("NEXUS_TRUST_GAIN")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(5),
                trust_loss: env::var("NEXUS_TRUST_LOSS")
                    .ok()
                    .and_then(|v| v.parse().ok())
                    .unwrap_or(10),
                sandbox_enabled: env::var("NEXUS_SANDBOX_ENABLED")
                    .ok()
                    .map(|v| v == "true" || v == "1")
                    .unwrap_or(true),
            },
        }
    }

    /// Parse the vault encryption key from hex into raw bytes.
    pub fn vault_key_bytes(&self) -> Result<[u8; 32], String> {
        let bytes = hex::decode(&self.vault.encryption_key_hex)
            .map_err(|e| format!("Invalid vault key hex: {}", e))?;
        if bytes.len() != 32 {
            return Err(format!(
                "Vault key must be 32 bytes (64 hex chars), got {} bytes",
                bytes.len()
            ));
        }
        let mut key = [0u8; 32];
        key.copy_from_slice(&bytes);
        Ok(key)
    }

    /// Get the server bind address string.
    pub fn bind_addr(&self) -> String {
        format!("{}:{}", self.server.host, self.server.port)
    }
}
