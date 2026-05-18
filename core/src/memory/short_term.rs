// =============================================================================
// NEXUS Core — Short-Term Memory (7-Day Summaries)
// =============================================================================
// Stores session summaries for the last 7 days in SQLite.
// Provides quick access to recent context and activity patterns.

use std::sync::Arc;
use sqlx::SqlitePool;
use chrono::{Utc, Duration as ChronoDuration};

use crate::db::queries;

/// A short-term memory summary entry.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct SessionSummary {
    pub id: String,
    pub conversation_id: String,
    pub summary: String,
    pub key_topics: Vec<String>,
    pub models_used: Vec<String>,
    pub tasks_completed: u32,
    pub created_at: String,
}

/// Short-term memory stores session summaries for the last 7 days.
#[derive(Debug)]
pub struct ShortTermMemory {
    pool: Arc<SqlitePool>,
    /// Retention period in days
    retention_days: i64,
}

impl ShortTermMemory {
    /// Create a new short-term memory store.
    pub fn new(pool: Arc<SqlitePool>, retention_days: i64) -> Self {
        Self { pool, retention_days }
    }

    /// Create with default 7-day retention.
    pub fn with_default_retention(pool: Arc<SqlitePool>) -> Self {
        Self::new(pool, 7)
    }

    /// Store a session summary.
    pub async fn store_summary(
        &self,
        conversation_id: &str,
        summary: &str,
        key_topics: &[String],
        models_used: &[String],
        tasks_completed: u32,
    ) -> Result<String, sqlx::Error> {
        let id = uuid::Uuid::new_v4().to_string();
        let now = Utc::now().to_rfc3339();

        // Store as a memory fact with type "short_term"
        let content = serde_json::json!({
            "conversation_id": conversation_id,
            "summary": summary,
            "key_topics": key_topics,
            "models_used": models_used,
            "tasks_completed": tasks_completed,
        })
        .to_string();

        queries::create_memory_fact(
            &self.pool,
            &id,
            "short_term",
            &content,
            0.8, // Default confidence for summaries
            conversation_id,
        )
        .await?;

        tracing::info!(
            conversation_id = conversation_id,
            "Stored short-term memory summary"
        );
        Ok(id)
    }

    /// Get summaries for the last N days.
    pub async fn get_recent_summaries(&self, days: i64) -> Result<Vec<SessionSummary>, sqlx::Error> {
        let since = (Utc::now() - ChronoDuration::days(days)).to_rfc3339();
        let facts = queries::search_memory_facts(&self.pool, "", Some("short_term"), 1000).await?;

        let mut summaries = Vec::new();
        for fact in facts {
            if fact.created_at >= since {
                if let Ok(parsed) = serde_json::from_str::<serde_json::Value>(&fact.content) {
                    summaries.push(SessionSummary {
                        id: fact.id,
                        conversation_id: parsed
                            .get("conversation_id")
                            .and_then(|v| v.as_str())
                            .unwrap_or("")
                            .to_string(),
                        summary: parsed
                            .get("summary")
                            .and_then(|v| v.as_str())
                            .unwrap_or("")
                            .to_string(),
                        key_topics: parsed
                            .get("key_topics")
                            .and_then(|v| v.as_array())
                            .map(|arr| {
                                arr.iter()
                                    .filter_map(|v| v.as_str().map(|s| s.to_string()))
                                    .collect()
                            })
                            .unwrap_or_default(),
                        models_used: parsed
                            .get("models_used")
                            .and_then(|v| v.as_array())
                            .map(|arr| {
                                arr.iter()
                                    .filter_map(|v| v.as_str().map(|s| s.to_string()))
                                    .collect()
                            })
                            .unwrap_or_default(),
                        tasks_completed: parsed
                            .get("tasks_completed")
                            .and_then(|v| v.as_u64())
                            .unwrap_or(0) as u32,
                        created_at: fact.created_at,
                    });
                }
            }
        }

        Ok(summaries)
    }

    /// Search short-term memory by topic.
    pub async fn search_by_topic(&self, topic: &str) -> Result<Vec<SessionSummary>, sqlx::Error> {
        let facts = queries::search_memory_facts(&self.pool, topic, Some("short_term"), 50).await?;

        let mut summaries = Vec::new();
        for fact in facts {
            if let Ok(parsed) = serde_json::from_str::<serde_json::Value>(&fact.content) {
                summaries.push(SessionSummary {
                    id: fact.id,
                    conversation_id: parsed
                        .get("conversation_id")
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string(),
                    summary: parsed
                        .get("summary")
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string(),
                    key_topics: parsed
                        .get("key_topics")
                        .and_then(|v| v.as_array())
                        .map(|arr| {
                            arr.iter()
                                .filter_map(|v| v.as_str().map(|s| s.to_string()))
                                .collect()
                        })
                        .unwrap_or_default(),
                    models_used: parsed
                        .get("models_used")
                        .and_then(|v| v.as_array())
                        .map(|arr| {
                            arr.iter()
                                .filter_map(|v| v.as_str().map(|s| s.to_string()))
                                .collect()
                        })
                        .unwrap_or_default(),
                    tasks_completed: parsed
                        .get("tasks_completed")
                        .and_then(|v| v.as_u64())
                        .unwrap_or(0) as u32,
                    created_at: fact.created_at,
                });
            }
        }

        Ok(summaries)
    }

    /// Prune summaries older than the retention period.
    pub async fn prune_expired(&self) -> Result<usize, sqlx::Error> {
        let cutoff = (Utc::now() - ChronoDuration::days(self.retention_days)).to_rfc3339();
        let facts = queries::search_memory_facts(&self.pool, "", Some("short_term"), 10000).await?;

        let mut pruned = 0;
        for fact in &facts {
            if fact.created_at < cutoff {
                queries::delete_memory_fact(&self.pool, &fact.id).await?;
                pruned += 1;
            }
        }

        if pruned > 0 {
            tracing::info!(pruned = pruned, "Pruned expired short-term memory entries");
        }
        Ok(pruned)
    }

    /// Get statistics about short-term memory.
    pub async fn get_stats(&self) -> Result<ShortTermMemoryStats, sqlx::Error> {
        let facts = queries::search_memory_facts(&self.pool, "", Some("short_term"), 10000).await?;
        Ok(ShortTermMemoryStats {
            total_entries: facts.len() as u64,
            retention_days: self.retention_days as u64,
        })
    }
}

/// Short-term memory statistics.
#[derive(Debug, Clone, serde::Serialize)]
pub struct ShortTermMemoryStats {
    pub total_entries: u64,
    pub retention_days: u64,
}
