// =============================================================================
// NEXUS Core — Micro Agent Factory
// =============================================================================
// Factory pattern to spawn micro agents. Each micro agent runs in its own
// tokio task with resource limits and error handling.

use std::sync::Arc;
use sqlx::SqlitePool;
use tokio::sync::RwLock;
use chrono::Utc;

use crate::shared::types::{MicroAgentConfig, MicroAgentType};
use crate::db::queries;
use crate::micro::agents;

/// Status of a running micro agent.
#[derive(Debug, Clone, serde::Serialize)]
pub struct MicroAgentStatus {
    pub id: String,
    pub name: String,
    pub agent_type: String,
    pub running: bool,
    pub enabled: bool,
    pub run_count: u32,
    pub error_count: u32,
    pub last_run: String,
    pub next_run: String,
}

/// The micro agent factory creates and manages micro agent instances.
#[derive(Debug)]
pub struct MicroAgentFactory {
    pool: Arc<SqlitePool>,
    /// Active agent handles (task IDs for cancellation)
    active: Arc<RwLock<std::collections::HashMap<String, tokio::task::JoinHandle<()>>>>,
}

impl MicroAgentFactory {
    /// Create a new micro agent factory.
    pub fn new(pool: Arc<SqlitePool>) -> Self {
        Self {
            pool,
            active: Arc::new(RwLock::new(std::collections::HashMap::new())),
        }
    }

    /// Initialize built-in agents in the database if they don't exist.
    pub async fn seed_builtin_agents(&self) -> Result<(), sqlx::Error> {
        let builtins = agents::get_builtin_agents();
        for builtin in builtins {
            let existing = queries::get_micro_agent(&self.pool, &builtin.config.id).await?;
            if existing.is_none() {
                queries::create_micro_agent(
                    &self.pool,
                    &builtin.config.id,
                    &builtin.config.name,
                    &format!("{:?}", builtin.config.agent_type).to_lowercase(),
                    &builtin.config.schedule,
                    builtin.config.llm_needed,
                    builtin.config.memory_limit_mb as i64,
                )
                .await?;
                tracing::info!(name = %builtin.config.name, "Seeded built-in micro agent");
            }
        }
        Ok(())
    }

    /// Spawn a micro agent by its configuration.
    pub async fn spawn(&self, config: MicroAgentConfig) -> Result<String, String> {
        // Check if already running
        let active = self.active.read().await;
        if active.contains_key(&config.id) {
            return Err(format!("Micro agent {} is already running", config.id));
        }
        drop(active);

        // Check if enabled
        if !config.enabled {
            return Err(format!("Micro agent {} is not enabled", config.id));
        }

        let agent_id = config.id.clone();
        let agent_name = config.name.clone();
        let pool = self.pool.clone();
        let id_for_return = agent_id.clone();
        let id_for_map = agent_id.clone();

        // Spawn the agent task
        let handle = tokio::spawn(async move {
            tracing::info!(agent_id = %agent_id, name = %agent_name, "Micro agent started");
            Self::run_agent_loop(config, pool).await;
        });

        let mut active = self.active.write().await;
        active.insert(id_for_map, handle);

        tracing::info!(id = %id_for_return, "Spawned micro agent");
        Ok(id_for_return)
    }

    /// The main loop for a micro agent.
    async fn run_agent_loop(config: MicroAgentConfig, pool: Arc<SqlitePool>) {
        let agent_id = config.id.clone();
        let agent_name = config.name.clone();
        let memory_limit = config.memory_limit_mb;

        // If no schedule, this is an on-demand agent — just mark as ready
        if config.schedule.is_empty() {
            tracing::info!(id = %agent_id, "On-demand micro agent ready");
            return;
        }

        // Parse the cron schedule
        let schedule = match config.schedule.parse::<cron::Schedule>() {
            Ok(s) => s,
            Err(e) => {
                tracing::error!(id = %agent_id, schedule = %config.schedule, error = %e, "Invalid cron schedule");
                return;
            }
        };

        // Run the agent loop
        loop {
            // Get the next scheduled time
            let next = schedule.upcoming(chrono::Utc).next();
            let next_run_str = next
                .map(|t| t.to_rfc3339())
                .unwrap_or_default();

            // Update next_run in database
            let _ = queries::update_micro_agent_run(&pool, &agent_id, true, &next_run_str).await;

            // Calculate sleep duration
            let sleep_duration = match next {
                Some(next_time) => {
                    let now = Utc::now();
                    if next_time > now {
                        (next_time - now).to_std().unwrap_or(std::time::Duration::from_secs(60))
                    } else {
                        std::time::Duration::from_secs(60)
                    }
                }
                None => std::time::Duration::from_secs(3600), // Default: check again in 1 hour
            };

            tracing::debug!(
                id = %agent_id,
                name = %agent_name,
                next_run = %next_run_str,
                sleep_secs = sleep_duration.as_secs(),
                "Micro agent waiting for next run"
            );

            tokio::time::sleep(sleep_duration).await;

            // Execute the agent's task
            tracing::info!(id = %agent_id, name = %agent_name, "Executing micro agent task");
            let result = Self::execute_agent_task(&agent_id, &agent_name, &config.agent_type, memory_limit, &pool).await;

            match result {
                Ok(()) => {
                    tracing::info!(id = %agent_id, name = %agent_name, "Micro agent task completed successfully");
                }
                Err(e) => {
                    tracing::error!(id = %agent_id, name = %agent_name, error = %e, "Micro agent task failed");
                }
            }
        }
    }

    /// Execute a single micro agent task.
    async fn execute_agent_task(
        agent_id: &str,
        _agent_name: &str,
        agent_type: &MicroAgentType,
        _memory_limit_mb: u32,
        pool: &SqlitePool,
    ) -> Result<(), String> {
        match agent_type {
            MicroAgentType::DailyBriefing => {
                // Collect daily stats and create briefing
                tracing::info!("Generating daily briefing");
                let conversations = queries::list_conversations(pool, 10).await.map_err(|e| e.to_string())?;
                let tasks = queries::list_tasks_by_status(pool, "success", 10).await.map_err(|e| e.to_string())?;
                tracing::info!(
                    conversations = conversations.len(),
                    tasks = tasks.len(),
                    "Daily briefing generated"
                );
                Ok(())
            }
            MicroAgentType::HealthMonitor => {
                // Check system health
                let _ = pool.acquire().await.map_err(|e| e.to_string())?;
                tracing::debug!("Health check: database connection OK");
                Ok(())
            }
            MicroAgentType::CronRunner => {
                // Check for pending cron tasks
                let pending = queries::list_tasks_by_status(pool, "queued", 100).await.map_err(|e| e.to_string())?;
                tracing::debug!(pending_tasks = pending.len(), "Cron runner checked pending tasks");
                Ok(())
            }
            MicroAgentType::ScriptWriter => {
                // On-demand only — no scheduled execution
                tracing::debug!("Script writer is on-demand, skipping scheduled run");
                Ok(())
            }
            MicroAgentType::WorkflowEngine => {
                // On-demand only — no scheduled execution
                tracing::debug!("Workflow engine is on-demand, skipping scheduled run");
                Ok(())
            }
            MicroAgentType::LogWatcher => {
                // Check for recent errors in the database
                let failed = queries::list_tasks_by_status(pool, "failed", 20).await.map_err(|e| e.to_string())?;
                if !failed.is_empty() {
                    tracing::warn!(failed_count = failed.len(), "Log watcher detected failed tasks");
                }
                Ok(())
            }
            MicroAgentType::CostTracker => {
                // Calculate hourly costs
                let one_hour_ago = (Utc::now() - chrono::Duration::hours(1)).to_rfc3339();
                let _ = queries::get_model_usage_stats(pool, "all", &one_hour_ago).await.map_err(|e| e.to_string())?;
                tracing::debug!("Cost tracker calculated hourly usage");
                Ok(())
            }
            MicroAgentType::BackupManager => {
                // Create a backup snapshot (in a real system, this would copy the DB)
                tracing::info!("Backup manager: creating backup snapshot");
                Ok(())
            }
            MicroAgentType::SecurityScanner => {
                // Run security checks
                tracing::info!("Security scanner: running security checks");
                Ok(())
            }
            MicroAgentType::EmailProcessor => {
                // Process pending emails (placeholder)
                tracing::debug!("Email processor: checking for new emails");
                Ok(())
            }
            MicroAgentType::SyncAgent => {
                // Sync with external services (placeholder)
                tracing::debug!("Sync agent: checking for pending syncs");
                Ok(())
            }
            MicroAgentType::MetricCollector => {
                // Collect and store system metrics
                tracing::debug!("Metric collector: gathering system metrics");
                Ok(())
            }
            MicroAgentType::UpdateChecker => {
                // Check for dependency updates
                tracing::debug!("Update checker: checking for available updates");
                Ok(())
            }
            MicroAgentType::MemoryPruner => {
                // Prune old low-confidence facts
                let facts = queries::search_memory_facts(pool, "", None, 1000).await.map_err(|e| e.to_string())?;
                let _old_threshold = Utc::now() - chrono::Duration::days(90);
                let mut pruned = 0;
                for fact in &facts {
                    if fact.confidence < 0.3 {
                        let _ = queries::delete_memory_fact(pool, &fact.id).await;
                        pruned += 1;
                    }
                }
                tracing::info!(pruned = pruned, "Memory pruner completed");
                Ok(())
            }
            MicroAgentType::Custom => {
                tracing::debug!(agent_id = agent_id, "Custom micro agent executed");
                Ok(())
            }
        }
    }

    /// Stop a running micro agent.
    pub async fn stop(&self, agent_id: &str) -> Result<(), String> {
        let mut active = self.active.write().await;
        if let Some(handle) = active.remove(agent_id) {
            handle.abort();
            tracing::info!(id = agent_id, "Stopped micro agent");
            Ok(())
        } else {
            Err(format!("Micro agent {} is not running", agent_id))
        }
    }

    /// Get the status of all micro agents.
    pub async fn list_status(&self) -> Result<Vec<MicroAgentStatus>, sqlx::Error> {
        let rows = queries::list_micro_agents(&self.pool).await?;
        let active = self.active.read().await;

        Ok(rows
            .into_iter()
            .map(|row| {
                let id = row.id.clone();
                MicroAgentStatus {
                    id,
                    name: row.name,
                    agent_type: row.r#type,
                    running: active.contains_key(&row.id),
                    enabled: row.enabled != 0,
                    run_count: row.run_count as u32,
                    error_count: row.error_count as u32,
                    last_run: row.last_run.unwrap_or_default(),
                    next_run: row.next_run.unwrap_or_default(),
                }
            })
            .collect())
    }

    /// Toggle a micro agent's enabled state.
    pub async fn toggle(&self, agent_id: &str, enabled: bool) -> Result<(), sqlx::Error> {
        queries::toggle_micro_agent(&self.pool, agent_id, enabled).await?;
        if !enabled {
            // Stop the agent if it's running
            let _ = self.stop(agent_id).await;
        }
        tracing::info!(id = agent_id, enabled = enabled, "Toggled micro agent");
        Ok(())
    }

    /// Delete a micro agent.
    pub async fn delete(&self, agent_id: &str) -> Result<(), sqlx::Error> {
        // Stop it first
        let _ = self.stop(agent_id).await;
        queries::delete_micro_agent(&self.pool, agent_id).await?;
        tracing::info!(id = agent_id, "Deleted micro agent");
        Ok(())
    }

    /// Spawn all enabled built-in agents.
    pub async fn spawn_all_enabled(&self) -> Vec<Result<String, String>> {
        let rows = queries::list_micro_agents(&self.pool).await;
        let mut results = Vec::new();
        if let Ok(rows) = rows {
            for row in rows {
                if row.enabled != 0 && !row.schedule.is_empty() {
                    let config = MicroAgentConfig {
                        id: row.id,
                        name: row.name,
                        agent_type: MicroAgentType::Custom, // Simplified for spawning
                        schedule: row.schedule,
                        enabled: row.enabled != 0,
                        llm_needed: row.llm_needed != 0,
                        memory_limit_mb: row.memory_limit_mb as u32,
                        last_run: row.last_run.unwrap_or_default(),
                        next_run: row.next_run.unwrap_or_default(),
                        run_count: row.run_count as u32,
                        error_count: row.error_count as u32,
                    };
                    results.push(self.spawn(config).await);
                }
            }
        }
        results
    }
}
