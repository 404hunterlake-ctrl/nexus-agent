// =============================================================================
// NEXUS Core — Long-Term Memory (Permanent Facts)
// =============================================================================
// Stores permanent facts with confidence scores in SQLite.
// Facts persist across sessions and are only removed when confidence
// drops below a threshold or explicitly deleted.

use std::sync::Arc;
use sqlx::SqlitePool;

use crate::db::queries;
use crate::shared::types::{MemoryFact, FactType};

/// Long-term memory configuration.
#[derive(Debug, Clone)]
pub struct LongTermMemoryConfig {
    /// Minimum confidence to keep a fact (below this, facts are auto-pruned)
    pub min_confidence: f64,
    /// Confidence boost when a fact is accessed
    pub access_confidence_boost: f64,
    /// Confidence decay factor per day (applied during pruning)
    pub daily_decay: f64,
}

impl Default for LongTermMemoryConfig {
    fn default() -> Self {
        Self {
            min_confidence: 0.1,
            access_confidence_boost: 0.05,
            daily_decay: 0.01,
        }
    }
}

/// Long-term memory stores permanent facts with confidence scores.
#[derive(Debug)]
pub struct LongTermMemory {
    pool: Arc<SqlitePool>,
    config: LongTermMemoryConfig,
}

impl LongTermMemory {
    /// Create a new long-term memory store.
    pub fn new(pool: Arc<SqlitePool>, config: LongTermMemoryConfig) -> Self {
        Self { pool, config }
    }

    /// Create with default configuration.
    pub fn with_defaults(pool: Arc<SqlitePool>) -> Self {
        Self::new(pool, LongTermMemoryConfig::default())
    }

    /// Store a new fact in long-term memory.
    pub async fn store_fact(
        &self,
        fact_type: FactType,
        content: &str,
        confidence: f64,
        source_conversation_id: &str,
    ) -> Result<String, sqlx::Error> {
        let id = uuid::Uuid::new_v4().to_string();
        let fact_type_str = serde_json::to_string(&fact_type)
            .unwrap_or_else(|_| "\"general\"".to_string())
            .trim_matches('"')
            .to_string();

        queries::create_memory_fact(
            &self.pool,
            &id,
            &fact_type_str,
            content,
            confidence,
            source_conversation_id,
        )
        .await?;

        tracing::info!(
            id = %id,
            fact_type = %fact_type_str,
            confidence = confidence,
            "Stored long-term memory fact"
        );
        Ok(id)
    }

    /// Retrieve a fact by ID.
    pub async fn get_fact(&self, id: &str) -> Result<Option<MemoryFact>, sqlx::Error> {
        let row = queries::get_memory_fact(&self.pool, id).await?;
        Ok(row.map(|r| self.row_to_fact(r)))
    }

    /// Search for facts by content.
    pub async fn search(
        &self,
        query: &str,
        limit: i64,
    ) -> Result<Vec<MemoryFact>, sqlx::Error> {
        let rows = queries::search_memory_facts(&self.pool, query, None, limit).await?;

        let mut facts: Vec<MemoryFact> = rows.into_iter().map(|r| self.row_to_fact(r)).collect();

        // Boost confidence for accessed facts
        for fact in &facts {
            let _ = queries::increment_fact_access(&self.pool, &fact.id).await;
        }

        Ok(facts)
    }

    /// Search for facts by type.
    pub async fn search_by_type(
        &self,
        fact_type: &FactType,
        query: &str,
        limit: i64,
    ) -> Result<Vec<MemoryFact>, sqlx::Error> {
        let fact_type_str = serde_json::to_string(fact_type)
            .unwrap_or_else(|_| "\"general\"".to_string())
            .trim_matches('"')
            .to_string();

        let rows = queries::search_memory_facts(&self.pool, query, Some(&fact_type_str), limit).await?;
        Ok(rows.into_iter().map(|r| self.row_to_fact(r)).collect())
    }

    /// Get all facts of a specific type.
    pub async fn get_facts_by_type(
        &self,
        fact_type: &FactType,
        limit: i64,
    ) -> Result<Vec<MemoryFact>, sqlx::Error> {
        let fact_type_str = serde_json::to_string(fact_type)
            .unwrap_or_else(|_| "\"general\"".to_string())
            .trim_matches('"')
            .to_string();

        let rows = queries::list_memory_facts_by_type(&self.pool, &fact_type_str, limit).await?;
        Ok(rows.into_iter().map(|r| self.row_to_fact(r)).collect())
    }

    /// Delete a fact by ID.
    pub async fn delete_fact(&self, id: &str) -> Result<(), sqlx::Error> {
        queries::delete_memory_fact(&self.pool, id).await?;
        tracing::info!(id = id, "Deleted long-term memory fact");
        Ok(())
    }

    /// Prune low-confidence facts.
    pub async fn prune_low_confidence(&self) -> Result<usize, sqlx::Error> {
        let facts = queries::search_memory_facts(&self.pool, "", None, 10000).await?;

        let mut pruned = 0;
        for fact in &facts {
            if fact.confidence < self.config.min_confidence {
                queries::delete_memory_fact(&self.pool, &fact.id).await?;
                pruned += 1;
            }
        }

        if pruned > 0 {
            tracing::info!(pruned = pruned, "Pruned low-confidence memory facts");
        }
        Ok(pruned)
    }

    /// Get statistics about long-term memory.
    pub async fn get_stats(&self) -> Result<LongTermMemoryStats, sqlx::Error> {
        let all_facts = queries::search_memory_facts(&self.pool, "", None, 10000).await?;
        let avg_confidence = if all_facts.is_empty() {
            0.0
        } else {
            all_facts.iter().map(|f| f.confidence).sum::<f64>() / all_facts.len() as f64
        };

        Ok(LongTermMemoryStats {
            total_facts: all_facts.len() as u64,
            avg_confidence,
            min_confidence_threshold: self.config.min_confidence,
        })
    }

    /// Consolidate a fact: increase confidence if similar fact exists,
    /// or create a new one if no similar fact is found.
    pub async fn consolidate(
        &self,
        content: &str,
        fact_type: FactType,
        confidence: f64,
        source_conversation_id: &str,
    ) -> Result<String, sqlx::Error> {
        // Search for existing similar facts
        let existing = self.search(content, 5).await?;

        // Check for near-duplicate facts (simple substring match)
        for fact in &existing {
            if content.len() > 10 && fact.content.contains(content) || content.contains(&fact.content) {
                // Similar fact exists — would boost confidence in a real system
                // For now, just return the existing fact ID
                tracing::debug!(
                    existing_id = %fact.id,
                    "Found similar existing fact, skipping consolidation"
                );
                return Ok(fact.id.clone());
            }
        }

        // No similar fact found — store new
        self.store_fact(fact_type, content, confidence, source_conversation_id).await
    }

    /// Convert a database row to a MemoryFact.
    fn row_to_fact(&self, row: crate::db::queries::MemoryFactRow) -> MemoryFact {
        let fact_type = parse_fact_type(&row.fact_type);
        MemoryFact {
            id: row.id,
            fact_type,
            content: row.content,
            confidence: row.confidence,
            access_count: row.access_count as u32,
            created_at: row.created_at,
            last_accessed: row.last_accessed,
            source_conversation_id: row.source_conversation_id,
        }
    }
}

/// Parse a fact type string into the FactType enum.
fn parse_fact_type(s: &str) -> FactType {
    match s {
        "preference" => FactType::Preference,
        "pattern" => FactType::Pattern,
        "relationship" => FactType::Relationship,
        "context" => FactType::Context,
        "skill" => FactType::Skill,
        _ => FactType::Context,
    }
}

/// Long-term memory statistics.
#[derive(Debug, Clone, serde::Serialize)]
pub struct LongTermMemoryStats {
    pub total_facts: u64,
    pub avg_confidence: f64,
    pub min_confidence_threshold: f64,
}
