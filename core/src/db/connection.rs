// =============================================================================
// NEXUS Core — SQLite Connection Pool
// =============================================================================

use sqlx::sqlite::{SqliteConnectOptions, SqlitePoolOptions, SqliteJournalMode, SqliteSynchronous};
use sqlx::SqlitePool;
use std::str::FromStr;
use std::sync::Arc;

use crate::config::AppConfig;

/// Shared database pool wrapper.
#[derive(Debug, Clone)]
pub struct Database {
    pub pool: Arc<SqlitePool>,
}

impl Database {
    /// Create a new database connection pool from config.
    pub async fn new(config: &AppConfig) -> Result<Self, sqlx::Error> {
        let options = SqliteConnectOptions::from_str(&config.database.url)?
            .create_if_missing(true)
            .journal_mode(SqliteJournalMode::Wal)
            .synchronous(SqliteSynchronous::Normal)
            .busy_timeout(std::time::Duration::from_secs(5));

        let pool = SqlitePoolOptions::new()
            .max_connections(config.database.max_connections)
            .connect_with(options)
            .await?;

        tracing::info!(
            "Database pool created with {} max connections",
            config.database.max_connections
        );

        Ok(Self {
            pool: Arc::new(pool),
        })
    }

    /// Get a reference to the underlying pool.
    pub fn pool(&self) -> &SqlitePool {
        &self.pool
    }

    /// Perform a health check on the database.
    pub async fn health_check(&self) -> Result<(), sqlx::Error> {
        sqlx::query("SELECT 1")
            .execute(self.pool.as_ref())
            .await?;
        Ok(())
    }

    /// Gracefully close the connection pool.
    pub async fn close(&self) {
        self.pool.close().await;
        tracing::info!("Database pool closed");
    }
}
