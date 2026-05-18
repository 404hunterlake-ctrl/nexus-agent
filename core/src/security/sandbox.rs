// =============================================================================
// NEXUS Core — Sandbox Configuration
// =============================================================================
// Manages sandbox execution environments for untrusted code.
// Defines resource limits, allowed operations, and isolation policies.

use serde::{Deserialize, Serialize};
use std::collections::HashSet;

/// Sandbox execution profile.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum SandboxProfile {
    /// Restricted: minimal permissions, no network, no filesystem writes
    Restricted,
    /// Standard: limited network, temp filesystem writes, no system modifications
    Standard,
    /// Trusted: broad permissions, network allowed, filesystem writes allowed
    Trusted,
    /// Unrestricted: full access (only for highly trusted agents)
    Unrestricted,
}

impl SandboxProfile {
    /// Get the default sandbox profile for an agent based on trust score.
    pub fn from_trust_score(score: u32) -> Self {
        match score {
            0..=30 => SandboxProfile::Restricted,
            31..=60 => SandboxProfile::Standard,
            61..=80 => SandboxProfile::Trusted,
            _ => SandboxProfile::Unrestricted,
        }
    }

    /// Get the maximum execution time in seconds for this profile.
    pub fn max_execution_time_secs(&self) -> u64 {
        match self {
            SandboxProfile::Restricted => 10,
            SandboxProfile::Standard => 60,
            SandboxProfile::Trusted => 300,
            SandboxProfile::Unrestricted => 3600,
        }
    }

    /// Get the maximum memory in MB for this profile.
    pub fn max_memory_mb(&self) -> u32 {
        match self {
            SandboxProfile::Restricted => 64,
            SandboxProfile::Standard => 256,
            SandboxProfile::Trusted => 1024,
            SandboxProfile::Unrestricted => 4096,
        }
    }

    /// Check if network access is allowed.
    pub fn allows_network(&self) -> bool {
        match self {
            SandboxProfile::Restricted => false,
            SandboxProfile::Standard => true,
            SandboxProfile::Trusted => true,
            SandboxProfile::Unrestricted => true,
        }
    }

    /// Check if filesystem write is allowed.
    pub fn allows_fs_write(&self) -> bool {
        match self {
            SandboxProfile::Restricted => false,
            SandboxProfile::Standard => true,
            SandboxProfile::Trusted => true,
            SandboxProfile::Unrestricted => true,
        }
    }

    /// Check if executing subprocesses is allowed.
    pub fn allows_subprocess(&self) -> bool {
        match self {
            SandboxProfile::Restricted => false,
            SandboxProfile::Standard => false,
            SandboxProfile::Trusted => true,
            SandboxProfile::Unrestricted => true,
        }
    }
}

/// Sandbox configuration for a specific execution.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SandboxConfig {
    /// The profile level
    pub profile: SandboxProfile,
    /// Maximum execution time in seconds
    pub max_execution_time_secs: u64,
    /// Maximum memory in MB
    pub max_memory_mb: u32,
    /// Whether network access is allowed
    pub network_allowed: bool,
    /// Whether filesystem writes are allowed
    pub fs_write_allowed: bool,
    /// Whether subprocess execution is allowed
    pub subprocess_allowed: bool,
    /// Allowed domains for network access (if network is allowed)
    pub allowed_domains: HashSet<String>,
    /// Allowed paths for filesystem access
    pub allowed_paths: HashSet<String>,
    /// Environment variables to pass to the sandbox
    pub env_vars: Vec<(String, String)>,
    /// Working directory for execution
    pub working_dir: String,
}

impl SandboxConfig {
    /// Create a new sandbox config from a profile.
    pub fn from_profile(profile: SandboxProfile) -> Self {
        Self {
            max_execution_time_secs: profile.max_execution_time_secs(),
            max_memory_mb: profile.max_memory_mb(),
            network_allowed: profile.allows_network(),
            fs_write_allowed: profile.allows_fs_write(),
            subprocess_allowed: profile.allows_subprocess(),
            profile,
            allowed_domains: HashSet::new(),
            allowed_paths: HashSet::new(),
            env_vars: Vec::new(),
            working_dir: "/tmp/nexus_sandbox".to_string(),
        }
    }

    /// Create a restricted sandbox config.
    pub fn restricted() -> Self {
        Self::from_profile(SandboxProfile::Restricted)
    }

    /// Create a standard sandbox config.
    pub fn standard() -> Self {
        let mut config = Self::from_profile(SandboxProfile::Standard);
        config.allowed_paths.insert("/tmp".to_string());
        config.allowed_domains.insert("api.openai.com".to_string());
        config.allowed_domains.insert("api.anthropic.com".to_string());
        config
    }

    /// Create a trusted sandbox config.
    pub fn trusted() -> Self {
        let mut config = Self::from_profile(SandboxProfile::Trusted);
        config.allowed_paths.insert("/tmp".to_string());
        config.allowed_paths.insert("/home".to_string());
        config
    }

    /// Add an allowed domain.
    pub fn allow_domain(&mut self, domain: &str) {
        self.allowed_domains.insert(domain.to_string());
    }

    /// Add an allowed path.
    pub fn allow_path(&mut self, path: &str) {
        self.allowed_paths.insert(path.to_string());
    }

    /// Add an environment variable.
    pub fn set_env(&mut self, key: &str, value: &str) {
        self.env_vars.push((key.to_string(), value.to_string()));
    }

    /// Validate that an execution request complies with this sandbox config.
    pub fn validate_request(
        &self,
        needs_network: bool,
        needs_fs_write: bool,
        needs_subprocess: bool,
        estimated_time_secs: u64,
        estimated_memory_mb: u32,
    ) -> Result<(), SandboxViolation> {
        if needs_network && !self.network_allowed {
            return Err(SandboxViolation::NetworkAccessDenied);
        }
        if needs_fs_write && !self.fs_write_allowed {
            return Err(SandboxViolation::FilesystemWriteDenied);
        }
        if needs_subprocess && !self.subprocess_allowed {
            return Err(SandboxViolation::SubprocessDenied);
        }
        if estimated_time_secs > self.max_execution_time_secs {
            return Err(SandboxViolation::ExecutionTimeExceeded {
                requested: estimated_time_secs,
                allowed: self.max_execution_time_secs,
            });
        }
        if estimated_memory_mb > self.max_memory_mb {
            return Err(SandboxViolation::MemoryExceeded {
                requested: estimated_memory_mb,
                allowed: self.max_memory_mb,
            });
        }
        Ok(())
    }

    /// Check if a domain is allowed.
    pub fn is_domain_allowed(&self, domain: &str) -> bool {
        if !self.network_allowed {
            return false;
        }
        if self.allowed_domains.is_empty() {
            return true; // Empty set means all domains allowed (if network is on)
        }
        self.allowed_domains.contains(domain)
    }

    /// Check if a path is allowed for the given access type.
    pub fn is_path_allowed(&self, path: &str, write: bool) -> bool {
        if write && !self.fs_write_allowed {
            return false;
        }
        if self.allowed_paths.is_empty() {
            return true; // Empty set means all paths allowed
        }
        self.allowed_paths.iter().any(|allowed| path.starts_with(allowed))
    }
}

/// Sandbox violation errors.
#[derive(Debug)]
pub enum SandboxViolation {
    NetworkAccessDenied,
    FilesystemWriteDenied,
    SubprocessDenied,
    ExecutionTimeExceeded { requested: u64, allowed: u64 },
    MemoryExceeded { requested: u32, allowed: u32 },
}

impl std::fmt::Display for SandboxViolation {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            SandboxViolation::NetworkAccessDenied => write!(f, "Network access denied by sandbox"),
            SandboxViolation::FilesystemWriteDenied => write!(f, "Filesystem write denied by sandbox"),
            SandboxViolation::SubprocessDenied => write!(f, "Subprocess execution denied by sandbox"),
            SandboxViolation::ExecutionTimeExceeded { requested, allowed } => {
                write!(f, "Execution time {}s exceeds sandbox limit {}s", requested, allowed)
            }
            SandboxViolation::MemoryExceeded { requested, allowed } => {
                write!(f, "Memory {}MB exceeds sandbox limit {}MB", requested, allowed)
            }
        }
    }
}

impl std::error::Error for SandboxViolation {}
