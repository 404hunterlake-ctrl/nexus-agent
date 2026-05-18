// =============================================================================
// NEXUS Core — Permission System
// =============================================================================
// Defines permission levels per action category. Actions require certain
// permission levels, and agents must have sufficient clearance.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// Permission level for actions.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum PermissionLevel {
    /// Public — anyone can perform
    Public,
    /// Standard — registered agents can perform
    Standard,
    /// Elevated — requires explicit permission
    Elevated,
    /// Admin — only admin-level agents can perform
    Admin,
    /// System — only the core system itself
    System,
}

/// Action categories that require permissions.
#[derive(Debug, Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum ActionCategory {
    /// File read operations
    FileRead,
    /// File write operations
    FileWrite,
    /// File delete operations
    FileDelete,
    /// Network requests
    NetworkAccess,
    /// Database read
    DatabaseRead,
    /// Database write
    DatabaseWrite,
    /// Database delete/modify schema
    DatabaseAdmin,
    /// Execute system commands
    CommandExecution,
    /// Manage other agents
    AgentManagement,
    /// Access vault secrets
    VaultAccess,
    /// Modify system configuration
    ConfigModification,
    /// Create/modify micro agents
    MicroAgentManagement,
    /// Access memory system
    MemoryAccess,
    /// Manage model routing
    ModelRouting,
    /// Security operations
    SecurityOperations,
}

/// Permission rule mapping an action to a required level.
#[derive(Debug, Clone)]
struct PermissionRule {
    action: ActionCategory,
    required_level: PermissionLevel,
    description: String,
}

/// The permission system manages access control for all operations.
#[derive(Debug)]
pub struct PermissionSystem {
    rules: HashMap<ActionCategory, PermissionRule>,
}

impl PermissionSystem {
    /// Create a new permission system with default rules.
    pub fn new() -> Self {
        let mut system = Self {
            rules: HashMap::new(),
        };
        system.load_default_rules();
        system
    }

    /// Load the default permission rules.
    fn load_default_rules(&mut self) {
        let defaults = vec![
            (ActionCategory::FileRead, PermissionLevel::Standard, "Read files from storage"),
            (ActionCategory::FileWrite, PermissionLevel::Elevated, "Write files to storage"),
            (ActionCategory::FileDelete, PermissionLevel::Admin, "Delete files from storage"),
            (ActionCategory::NetworkAccess, PermissionLevel::Standard, "Make network requests"),
            (ActionCategory::DatabaseRead, PermissionLevel::Standard, "Read from database"),
            (ActionCategory::DatabaseWrite, PermissionLevel::Elevated, "Write to database"),
            (ActionCategory::DatabaseAdmin, PermissionLevel::Admin, "Administer database schema"),
            (ActionCategory::CommandExecution, PermissionLevel::Elevated, "Execute system commands"),
            (ActionCategory::AgentManagement, PermissionLevel::Admin, "Manage agent lifecycle"),
            (ActionCategory::VaultAccess, PermissionLevel::Admin, "Access encrypted vault"),
            (ActionCategory::ConfigModification, PermissionLevel::System, "Modify system configuration"),
            (ActionCategory::MicroAgentManagement, PermissionLevel::Elevated, "Manage micro agents"),
            (ActionCategory::MemoryAccess, PermissionLevel::Standard, "Access memory system"),
            (ActionCategory::ModelRouting, PermissionLevel::Elevated, "Configure model routing"),
            (ActionCategory::SecurityOperations, PermissionLevel::System, "Security operations"),
        ];

        for (action, level, desc) in defaults {
            self.rules.insert(action.clone(), PermissionRule {
                action,
                required_level: level,
                description: desc.to_string(),
            });
        }
    }

    /// Check if a permission level is sufficient for an action.
    pub fn check_permission(&self, action: &ActionCategory, agent_level: &PermissionLevel) -> PermissionCheckResult {
        if let Some(rule) = self.rules.get(action) {
            let granted = agent_level >= &rule.required_level;
            PermissionCheckResult {
                action: action.clone(),
                required_level: rule.required_level.clone(),
                agent_level: agent_level.clone(),
                granted,
                reason: if granted {
                    format!("Permission granted: {} >= {}", level_name(&agent_level), level_name(&rule.required_level))
                } else {
                    format!("Permission denied: {} < {}", level_name(&agent_level), level_name(&rule.required_level))
                },
            }
        } else {
            // Default deny for unknown actions
            PermissionCheckResult {
                action: action.clone(),
                required_level: PermissionLevel::System,
                agent_level: agent_level.clone(),
                granted: false,
                reason: "No permission rule defined for this action".to_string(),
            }
        }
    }

    /// Set the required permission level for an action.
    pub fn set_permission_level(&mut self, action: ActionCategory, level: PermissionLevel) {
        let description = self.rules.get(&action)
            .map(|r| r.description.clone())
            .unwrap_or_else(|| "Custom permission rule".to_string());
        self.rules.insert(action.clone(), PermissionRule {
            action,
            required_level: level,
            description,
        });
    }

    /// Get the required permission level for an action.
    pub fn get_required_level(&self, action: &ActionCategory) -> Option<&PermissionLevel> {
        self.rules.get(action).map(|r| &r.required_level)
    }

    /// Get all permission rules.
    pub fn list_rules(&self) -> Vec<PermissionRuleInfo> {
        self.rules.values().map(|r| PermissionRuleInfo {
            action: format!("{:?}", r.action),
            required_level: format!("{:?}", r.required_level),
            description: r.description.clone(),
        }).collect()
    }
}

/// Result of a permission check.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PermissionCheckResult {
    pub action: ActionCategory,
    pub required_level: PermissionLevel,
    pub agent_level: PermissionLevel,
    pub granted: bool,
    pub reason: String,
}

/// Permission rule information for API responses.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PermissionRuleInfo {
    pub action: String,
    pub required_level: String,
    pub description: String,
}

/// Get a human-readable name for a permission level.
fn level_name(level: &PermissionLevel) -> &'static str {
    match level {
        PermissionLevel::Public => "public",
        PermissionLevel::Standard => "standard",
        PermissionLevel::Elevated => "elevated",
        PermissionLevel::Admin => "admin",
        PermissionLevel::System => "system",
    }
}

/// Determine the permission level for an agent based on its type and trust score.
pub fn agent_permission_level(agent_type: &str, trust_score: u32) -> PermissionLevel {
    match agent_type {
        "main" | "supervisor" => PermissionLevel::Admin,
        "security_guard" | "sandbox" => PermissionLevel::System,
        "coder" | "developer" | "cloud_ops" => {
            if trust_score >= 80 {
                PermissionLevel::Elevated
            } else {
                PermissionLevel::Standard
            }
        }
        "tool_smith" | "skill_smith" | "data_analyst" => PermissionLevel::Standard,
        "micro" => {
            if trust_score >= 60 {
                PermissionLevel::Standard
            } else {
                PermissionLevel::Public
            }
        }
        _ => PermissionLevel::Public,
    }
}
