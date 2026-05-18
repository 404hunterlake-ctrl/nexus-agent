// =============================================================================
// NEXUS Core — Built-in Micro Agent Definitions
// =============================================================================
// Defines the 14 built-in micro agent types with their schedules,
// LLM requirements, and memory limits.

use crate::shared::types::{MicroAgentConfig, MicroAgentType};

/// A built-in micro agent definition.
#[derive(Debug, Clone)]
pub struct BuiltinMicroAgent {
    pub config: MicroAgentConfig,
    pub description: String,
}

/// Get all 14 built-in micro agent definitions.
pub fn get_builtin_agents() -> Vec<BuiltinMicroAgent> {
    vec![
        BuiltinMicroAgent {
            description: "Generates a daily briefing summarizing key activities, tasks, and metrics".into(),
            config: MicroAgentConfig {
                id: "micro-daily-briefing".into(),
                name: "Daily Briefing".into(),
                agent_type: MicroAgentType::DailyBriefing,
                schedule: "0 8 * * *".into(), // 8 AM daily
                enabled: true,
                llm_needed: true,
                memory_limit_mb: 64,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Monitors system health including CPU, memory, disk, and service status".into(),
            config: MicroAgentConfig {
                id: "micro-health-monitor".into(),
                name: "Health Monitor".into(),
                agent_type: MicroAgentType::HealthMonitor,
                schedule: "*/5 * * * *".into(), // Every 5 minutes
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 32,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Runs scheduled cron tasks and custom scripts".into(),
            config: MicroAgentConfig {
                id: "micro-cron-runner".into(),
                name: "Cron Runner".into(),
                agent_type: MicroAgentType::CronRunner,
                schedule: "* * * * *".into(), // Every minute
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 64,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Writes and manages scripts based on user requests".into(),
            config: MicroAgentConfig {
                id: "micro-script-writer".into(),
                name: "Script Writer".into(),
                agent_type: MicroAgentType::ScriptWriter,
                schedule: "".into(), // On-demand only
                enabled: true,
                llm_needed: true,
                memory_limit_mb: 128,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Orchestrates multi-step workflows and pipelines".into(),
            config: MicroAgentConfig {
                id: "micro-workflow-engine".into(),
                name: "Workflow Engine".into(),
                agent_type: MicroAgentType::WorkflowEngine,
                schedule: "".into(), // On-demand only
                enabled: true,
                llm_needed: true,
                memory_limit_mb: 256,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Watches log files for errors, warnings, and patterns".into(),
            config: MicroAgentConfig {
                id: "micro-log-watcher".into(),
                name: "Log Watcher".into(),
                agent_type: MicroAgentType::LogWatcher,
                schedule: "*/2 * * * *".into(), // Every 2 minutes
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 64,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Tracks API costs and token usage across all models".into(),
            config: MicroAgentConfig {
                id: "micro-cost-tracker".into(),
                name: "Cost Tracker".into(),
                agent_type: MicroAgentType::CostTracker,
                schedule: "0 * * * *".into(), // Every hour
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 32,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Manages automated backups of database and storage".into(),
            config: MicroAgentConfig {
                id: "micro-backup-manager".into(),
                name: "Backup Manager".into(),
                agent_type: MicroAgentType::BackupManager,
                schedule: "0 2 * * *".into(), // 2 AM daily
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 128,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Scans for security vulnerabilities, exposed keys, and misconfigurations".into(),
            config: MicroAgentConfig {
                id: "micro-security-scanner".into(),
                name: "Security Scanner".into(),
                agent_type: MicroAgentType::SecurityScanner,
                schedule: "0 */6 * * *".into(), // Every 6 hours
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 64,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Processes incoming emails and extracts action items".into(),
            config: MicroAgentConfig {
                id: "micro-email-processor".into(),
                name: "Email Processor".into(),
                agent_type: MicroAgentType::EmailProcessor,
                schedule: "*/15 * * * *".into(), // Every 15 minutes
                enabled: false, // Requires email config
                llm_needed: true,
                memory_limit_mb: 64,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Synchronizes data between NEXUS and external services".into(),
            config: MicroAgentConfig {
                id: "micro-sync-agent".into(),
                name: "Sync Agent".into(),
                agent_type: MicroAgentType::SyncAgent,
                schedule: "*/30 * * * *".into(), // Every 30 minutes
                enabled: false, // Requires external service config
                llm_needed: false,
                memory_limit_mb: 64,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Collects and aggregates system metrics for monitoring".into(),
            config: MicroAgentConfig {
                id: "micro-metric-collector".into(),
                name: "Metric Collector".into(),
                agent_type: MicroAgentType::MetricCollector,
                schedule: "*/1 * * * *".into(), // Every minute
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 32,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Checks for updates to dependencies and system components".into(),
            config: MicroAgentConfig {
                id: "micro-update-checker".into(),
                name: "Update Checker".into(),
                agent_type: MicroAgentType::UpdateChecker,
                schedule: "0 9 * * 1".into(), // 9 AM every Monday
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 32,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
        BuiltinMicroAgent {
            description: "Prunes old and low-confidence memory facts to keep memory efficient".into(),
            config: MicroAgentConfig {
                id: "micro-memory-pruner".into(),
                name: "Memory Pruner".into(),
                agent_type: MicroAgentType::MemoryPruner,
                schedule: "0 3 * * *".into(), // 3 AM daily
                enabled: true,
                llm_needed: false,
                memory_limit_mb: 32,
                last_run: String::new(),
                next_run: String::new(),
                run_count: 0,
                error_count: 0,
            },
        },
    ]
}

/// Get a built-in agent definition by type.
pub fn get_builtin_by_type(agent_type: &MicroAgentType) -> Option<BuiltinMicroAgent> {
    get_builtin_agents()
        .into_iter()
        .find(|a| &a.config.agent_type == agent_type)
}

/// Get a built-in agent definition by ID.
pub fn get_builtin_by_id(id: &str) -> Option<BuiltinMicroAgent> {
    get_builtin_agents()
        .into_iter()
        .find(|a| a.config.id == id)
}
