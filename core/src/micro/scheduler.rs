// =============================================================================
// NEXUS Core — Micro Agent Scheduler
// =============================================================================
// Cron-based scheduler that tracks schedules and determines which micro
// agents need to run next.

use chrono::{Utc, DateTime, Duration as ChronoDuration};
use cron::Schedule;
use std::collections::HashMap;
use std::str::FromStr;

use crate::shared::types::MicroAgentConfig;

/// A scheduled micro agent entry.
#[derive(Debug, Clone)]
pub struct ScheduledAgent {
    pub config: MicroAgentConfig,
    pub next_run: Option<DateTime<Utc>>,
    pub last_run: Option<DateTime<Utc>>,
}

/// The scheduler tracks and manages micro agent schedules.
#[derive(Debug)]
pub struct MicroAgentScheduler {
    scheduled: HashMap<String, ScheduledAgent>,
}

impl MicroAgentScheduler {
    /// Create a new scheduler.
    pub fn new() -> Self {
        Self {
            scheduled: HashMap::new(),
        }
    }

    /// Register a micro agent with the scheduler.
    pub fn register(&mut self, config: MicroAgentConfig) {
        let next_run = Self::calculate_next_run(&config.schedule);
        let last_run = if config.last_run.is_empty() {
            None
        } else {
            DateTime::parse_from_rfc3339(&config.last_run)
                .ok()
                .map(|dt| dt.with_timezone(&Utc))
        };

        self.scheduled.insert(config.id.clone(), ScheduledAgent {
            config,
            next_run,
            last_run,
        });
    }

    /// Unregister a micro agent from the scheduler.
    pub fn unregister(&mut self, agent_id: &str) {
        self.scheduled.remove(agent_id);
    }

    /// Get all agents that are due to run now.
    pub fn get_due_agents(&mut self) -> Vec<MicroAgentConfig> {
        let now = Utc::now();
        let mut due = Vec::new();

        for (id, agent) in self.scheduled.iter_mut() {
            if !agent.config.enabled {
                continue;
            }
            if agent.config.schedule.is_empty() {
                continue; // On-demand agents are never "due"
            }

            // Recalculate next run if needed
            if agent.next_run.is_none() {
                agent.next_run = Self::calculate_next_run(&agent.config.schedule);
            }

            if let Some(next_run) = agent.next_run {
                if now >= next_run {
                    due.push(agent.config.clone());
                    // Update last_run and calculate next
                    agent.last_run = Some(now);
                    agent.next_run = Self::calculate_next_run(&agent.config.schedule);
                    tracing::debug!(id = id, "Micro agent is due for execution");
                }
            }
        }

        due
    }

    /// Get the next scheduled run time across all agents.
    pub fn get_next_scheduled_run(&self) -> Option<DateTime<Utc>> {
        self.scheduled
            .values()
            .filter_map(|a| a.next_run)
            .min()
    }

    /// Get the time until the next scheduled run.
    pub fn time_until_next_run(&self) -> Option<ChronoDuration> {
        self.get_next_scheduled_run()
            .map(|next| {
                let now = Utc::now();
                if next > now {
                    next - now
                } else {
                    ChronoDuration::zero()
                }
            })
    }

    /// Update the schedule for a specific agent.
    pub fn update_schedule(&mut self, agent_id: &str, schedule: &str) -> Result<(), String> {
        if let Some(agent) = self.scheduled.get_mut(agent_id) {
            // Validate the cron expression
            let _ = schedule.parse::<cron::Schedule>()
                .map_err(|e| format!("Invalid cron schedule: {}", e))?;
            agent.config.schedule = schedule.to_string();
            agent.next_run = Self::calculate_next_run(schedule);
            tracing::info!(id = agent_id, schedule = schedule, "Updated micro agent schedule");
            Ok(())
        } else {
            Err(format!("Agent {} not found in scheduler", agent_id))
        }
    }

    /// Get all scheduled agents.
    pub fn list_scheduled(&self) -> Vec<&ScheduledAgent> {
        self.scheduled.values().collect()
    }

    /// Get the count of scheduled agents.
    pub fn count(&self) -> usize {
        self.scheduled.len()
    }

    /// Calculate the next run time from a cron expression.
    fn calculate_next_run(schedule: &str) -> Option<DateTime<Utc>> {
        if schedule.is_empty() {
            return None;
        }
        Schedule::from_str(schedule)
            .ok()
            .and_then(|s| s.upcoming(chrono::Utc).next())
    }

    /// Record that an agent has completed a run.
    pub fn record_run(&mut self, agent_id: &str, success: bool) {
        if let Some(agent) = self.scheduled.get_mut(agent_id) {
            agent.last_run = Some(Utc::now());
            agent.config.run_count += 1;
            if !success {
                agent.config.error_count += 1;
            }
            agent.next_run = Self::calculate_next_run(&agent.config.schedule);
        }
    }
}
