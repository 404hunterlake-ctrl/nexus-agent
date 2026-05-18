// =============================================================================
// NEXUS Core — Trust Score Tracking
// =============================================================================
// Tracks trust scores per action category. Scores start low, increase with
// successful execution, and decrease with failures. Auto-execute threshold
// at score > 80.

use std::sync::Arc;
use sqlx::SqlitePool;
use tokio::sync::RwLock;

use crate::config::SecurityConfig;
use crate::db::queries;
use crate::shared::types::TrustAction;

/// Trust manager handles trust score tracking and decisions.
#[derive(Debug)]
pub struct TrustManager {
    pool: Arc<SqlitePool>,
    config: SecurityConfig,
    /// In-memory cache of trust actions for fast lookups
    cache: Arc<RwLock<std::collections::HashMap<String, TrustAction>>>,
}

impl TrustManager {
    /// Create a new trust manager.
    pub fn new(pool: Arc<SqlitePool>, config: SecurityConfig) -> Self {
        Self {
            pool,
            config,
            cache: Arc::new(RwLock::new(std::collections::HashMap::new())),
        }
    }

    /// Initialize the trust manager by loading existing trust actions from DB.
    pub async fn initialize(&self) -> Result<(), sqlx::Error> {
        let rows = queries::list_trust_actions(&self.pool).await?;
        let mut cache = self.cache.write().await;
        for row in rows {
            cache.insert(row.action_category.clone(), TrustAction {
                action_category: row.action_category,
                current_score: row.current_score as u32,
                required_approvals: row.required_approvals as u32,
                auto_execute: row.auto_execute != 0,
                total_executions: row.total_executions as u32,
                successful_executions: row.successful_executions as u32,
                failed_executions: row.failed_executions as u32,
            });
        }
        tracing::info!("Loaded {} trust actions from database", cache.len());

        // Seed default categories if they don't exist
        self.seed_defaults().await?;
        Ok(())
    }

    /// Seed default trust action categories.
    async fn seed_defaults(&self) -> Result<(), sqlx::Error> {
        let defaults = [
            ("file_write", 30, 1),
            ("file_delete", 15, 2),
            ("command_execution", 20, 1),
            ("network_access", 50, 1),
            ("database_write", 25, 1),
            ("database_delete", 10, 2),
            ("vault_access", 15, 2),
            ("agent_spawn", 40, 1),
            ("config_change", 10, 3),
            ("system_modification", 5, 3),
        ];

        for (category, score, approvals) in &defaults {
            let existing = queries::get_trust_action(&self.pool, category).await?;
            if existing.is_none() {
                let auto_exec = *score >= self.config.auto_execute_threshold;
                queries::upsert_trust_action(
                    &self.pool,
                    category,
                    *score as i64,
                    *approvals as i64,
                    auto_exec,
                )
                .await?;

                let mut cache = self.cache.write().await;
                cache.insert(category.to_string(), TrustAction {
                    action_category: category.to_string(),
                    current_score: *score,
                    required_approvals: *approvals,
                    auto_execute: auto_exec,
                    total_executions: 0,
                    successful_executions: 0,
                    failed_executions: 0,
                });
            }
        }

        Ok(())
    }

    /// Check if an action can be auto-executed based on trust score.
    pub async fn can_auto_execute(&self, action_category: &str) -> bool {
        let cache = self.cache.read().await;
        if let Some(action) = cache.get(action_category) {
            action.current_score >= self.config.auto_execute_threshold
        } else {
            false // Unknown actions cannot be auto-executed
        }
    }

    /// Get the trust action for a category.
    pub async fn get_trust_action(&self, action_category: &str) -> Option<TrustAction> {
        let cache = self.cache.read().await;
        cache.get(action_category).cloned()
    }

    /// Record a successful execution and update trust score.
    pub async fn record_success(&self, action_category: &str) -> Result<(), sqlx::Error> {
        queries::record_trust_execution(
            &self.pool,
            action_category,
            true,
            self.config.trust_gain as i64,
            0,
        )
        .await?;

        let mut cache = self.cache.write().await;
        if let Some(action) = cache.get_mut(action_category) {
            action.current_score = (action.current_score + self.config.trust_gain).min(100);
            action.total_executions += 1;
            action.successful_executions += 1;
            action.auto_execute = action.current_score >= self.config.auto_execute_threshold;
        } else {
            let initial = self.config.initial_trust_score + self.config.trust_gain;
            cache.insert(action_category.to_string(), TrustAction {
                action_category: action_category.to_string(),
                current_score: initial.min(100),
                required_approvals: 1,
                auto_execute: initial >= self.config.auto_execute_threshold,
                total_executions: 1,
                successful_executions: 1,
                failed_executions: 0,
            });
        }

        tracing::info!(
            action_category = action_category,
            "Recorded successful execution"
        );
        Ok(())
    }

    /// Record a failed execution and update trust score.
    pub async fn record_failure(&self, action_category: &str) -> Result<(), sqlx::Error> {
        queries::record_trust_execution(
            &self.pool,
            action_category,
            false,
            0,
            self.config.trust_loss as i64,
        )
        .await?;

        let mut cache = self.cache.write().await;
        if let Some(action) = cache.get_mut(action_category) {
            action.current_score = action.current_score.saturating_sub(self.config.trust_loss);
            action.total_executions += 1;
            action.failed_executions += 1;
            action.auto_execute = action.current_score >= self.config.auto_execute_threshold;
        } else {
            let initial = self.config.initial_trust_score.saturating_sub(self.config.trust_loss);
            cache.insert(action_category.to_string(), TrustAction {
                action_category: action_category.to_string(),
                current_score: initial,
                required_approvals: 1,
                auto_execute: false,
                total_executions: 1,
                successful_executions: 0,
                failed_executions: 1,
            });
        }

        tracing::warn!(
            action_category = action_category,
            "Recorded failed execution"
        );
        Ok(())
    }

    /// Get all trust actions.
    pub async fn list_all(&self) -> Vec<TrustAction> {
        let cache = self.cache.read().await;
        cache.values().cloned().collect()
    }

    /// Manually set a trust score for a category.
    pub async fn set_trust_score(
        &self,
        action_category: &str,
        score: u32,
    ) -> Result<(), sqlx::Error> {
        let auto_execute = score >= self.config.auto_execute_threshold;
        queries::upsert_trust_action(
            &self.pool,
            action_category,
            score as i64,
            if score >= 80 { 0 } else if score >= 50 { 1 } else { 2 },
            auto_execute,
        )
        .await?;

        let mut cache = self.cache.write().await;
        cache.insert(action_category.to_string(), TrustAction {
            action_category: action_category.to_string(),
            current_score: score,
            required_approvals: if score >= 80 { 0 } else if score >= 50 { 1 } else { 2 },
            auto_execute,
            total_executions: 0,
            successful_executions: 0,
            failed_executions: 0,
        });

        tracing::info!(
            action_category = action_category,
            score = score,
            "Manually set trust score"
        );
        Ok(())
    }

    /// Reset all trust scores to their initial values.
    pub async fn reset_all(&self) -> Result<(), sqlx::Error> {
        let categories = [
            "file_write", "file_delete", "command_execution", "network_access",
            "database_write", "database_delete", "vault_access", "agent_spawn",
            "config_change", "system_modification",
        ];

        for category in &categories {
            queries::upsert_trust_action(
                &self.pool,
                category,
                self.config.initial_trust_score as i64,
                1,
                false,
            )
            .await?;
        }

        // Reload cache from DB
        let rows = queries::list_trust_actions(&self.pool).await?;
        let mut cache = self.cache.write().await;
        cache.clear();
        for row in rows {
            cache.insert(row.action_category.clone(), TrustAction {
                action_category: row.action_category,
                current_score: row.current_score as u32,
                required_approvals: row.required_approvals as u32,
                auto_execute: row.auto_execute != 0,
                total_executions: row.total_executions as u32,
                successful_executions: row.successful_executions as u32,
                failed_executions: row.failed_executions as u32,
            });
        }

        tracing::info!("Reset all trust scores to initial values");
        Ok(())
    }

    /// Get the auto-execute threshold.
    pub fn auto_execute_threshold(&self) -> u32 {
        self.config.auto_execute_threshold
    }
}
