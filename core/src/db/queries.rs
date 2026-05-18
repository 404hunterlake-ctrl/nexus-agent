// =============================================================================
// NEXUS Core — Common Database Queries
// =============================================================================
// Provides typed query helpers for all database operations.

use sqlx::SqlitePool;
use chrono::Utc;

// ---------------------------------------------------------------------------
// Conversation Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct ConversationRow {
    pub id: String,
    pub title: String,
    pub created_at: String,
    pub updated_at: String,
    pub metadata: String,
}

pub async fn create_conversation(
    pool: &SqlitePool,
    id: &str,
    title: &str,
    metadata: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO conversations (id, title, created_at, updated_at, metadata) VALUES (?, ?, ?, ?, ?)"
    )
    .bind(id)
    .bind(title)
    .bind(&now)
    .bind(&now)
    .bind(metadata)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_conversation(pool: &SqlitePool, id: &str) -> Result<Option<ConversationRow>, sqlx::Error> {
    sqlx::query_as::<_, ConversationRow>(
        "SELECT * FROM conversations WHERE id = ?"
    )
    .bind(id)
    .fetch_optional(pool)
    .await
}

pub async fn list_conversations(pool: &SqlitePool, limit: i64) -> Result<Vec<ConversationRow>, sqlx::Error> {
    sqlx::query_as::<_, ConversationRow>(
        "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?"
    )
    .bind(limit)
    .fetch_all(pool)
    .await
}

pub async fn update_conversation(pool: &SqlitePool, id: &str, title: &str) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?"
    )
    .bind(title)
    .bind(&now)
    .bind(id)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn delete_conversation(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    sqlx::query("DELETE FROM conversations WHERE id = ?")
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

// ---------------------------------------------------------------------------
// Message Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct MessageRow {
    pub id: String,
    pub conversation_id: String,
    pub role: String,
    pub content: String,
    pub model_used: String,
    pub tokens: i64,
    pub created_at: String,
}

pub async fn add_message(
    pool: &SqlitePool,
    id: &str,
    conversation_id: &str,
    role: &str,
    content: &str,
    model_used: &str,
    tokens: i64,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO messages (id, conversation_id, role, content, model_used, tokens, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    .bind(id)
    .bind(conversation_id)
    .bind(role)
    .bind(content)
    .bind(model_used)
    .bind(tokens)
    .bind(&now)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_conversation_messages(
    pool: &SqlitePool,
    conversation_id: &str,
) -> Result<Vec<MessageRow>, sqlx::Error> {
    sqlx::query_as::<_, MessageRow>(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC"
    )
    .bind(conversation_id)
    .fetch_all(pool)
    .await
}

// ---------------------------------------------------------------------------
// Task Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct TaskRow {
    pub id: String,
    pub parent_id: Option<String>,
    pub r#type: String,
    pub prompt: String,
    pub status: String,
    pub result: Option<String>,
    pub model_used: String,
    pub agent_id: String,
    pub created_at: String,
    pub completed_at: Option<String>,
}

pub async fn create_task(
    pool: &SqlitePool,
    id: &str,
    parent_id: Option<&str>,
    task_type: &str,
    prompt: &str,
    status: &str,
    agent_id: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO tasks (id, parent_id, type, prompt, status, model_used, agent_id, created_at) VALUES (?, ?, ?, ?, ?, '', ?, ?)"
    )
    .bind(id)
    .bind(parent_id)
    .bind(task_type)
    .bind(prompt)
    .bind(status)
    .bind(agent_id)
    .bind(&now)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn update_task_status(
    pool: &SqlitePool,
    id: &str,
    status: &str,
    result: Option<&str>,
    model_used: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    let completed_at = if status == "success" || status == "failed" || status == "partial" {
        Some(now)
    } else {
        None
    };
    sqlx::query(
        "UPDATE tasks SET status = ?, result = ?, model_used = ?, completed_at = ? WHERE id = ?"
    )
    .bind(status)
    .bind(result)
    .bind(model_used)
    .bind(&completed_at)
    .bind(id)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_task(pool: &SqlitePool, id: &str) -> Result<Option<TaskRow>, sqlx::Error> {
    sqlx::query_as::<_, TaskRow>("SELECT * FROM tasks WHERE id = ?")
        .bind(id)
        .fetch_optional(pool)
        .await
}

pub async fn list_tasks_by_status(
    pool: &SqlitePool,
    status: &str,
    limit: i64,
) -> Result<Vec<TaskRow>, sqlx::Error> {
    sqlx::query_as::<_, TaskRow>(
        "SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?"
    )
    .bind(status)
    .bind(limit)
    .fetch_all(pool)
    .await
}

pub async fn list_tasks(
    pool: &SqlitePool,
    limit: i64,
) -> Result<Vec<TaskRow>, sqlx::Error> {
    sqlx::query_as::<_, TaskRow>(
        "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?"
    )
    .bind(limit)
    .fetch_all(pool)
    .await
}

// ---------------------------------------------------------------------------
// Agent Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct AgentRow {
    pub id: String,
    pub r#type: String,
    pub status: String,
    pub config: String,
    pub last_heartbeat: String,
    pub created_at: String,
}

pub async fn register_agent(
    pool: &SqlitePool,
    id: &str,
    agent_type: &str,
    config: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT OR REPLACE INTO agents (id, type, status, config, last_heartbeat, created_at) VALUES (?, ?, 'idle', ?, ?, ?)"
    )
    .bind(id)
    .bind(agent_type)
    .bind(config)
    .bind(&now)
    .bind(&now)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn update_agent_status(
    pool: &SqlitePool,
    id: &str,
    status: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "UPDATE agents SET status = ?, last_heartbeat = ? WHERE id = ?"
    )
    .bind(status)
    .bind(&now)
    .bind(id)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn list_agents(pool: &SqlitePool) -> Result<Vec<AgentRow>, sqlx::Error> {
    sqlx::query_as::<_, AgentRow>("SELECT * FROM agents ORDER BY created_at ASC")
        .fetch_all(pool)
        .await
}

pub async fn get_agent(pool: &SqlitePool, id: &str) -> Result<Option<AgentRow>, sqlx::Error> {
    sqlx::query_as::<_, AgentRow>("SELECT * FROM agents WHERE id = ?")
        .bind(id)
        .fetch_optional(pool)
        .await
}

pub async fn delete_agent(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    sqlx::query("DELETE FROM agents WHERE id = ?")
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

// ---------------------------------------------------------------------------
// Vault Entry Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct VaultEntryRow {
    pub id: String,
    pub service: String,
    pub key_type: String,
    pub encrypted_value: String,
    pub created_at: String,
    pub last_used: Option<String>,
    pub last_verified: Option<String>,
    pub is_valid: i64,
}

pub async fn create_vault_entry(
    pool: &SqlitePool,
    id: &str,
    service: &str,
    key_type: &str,
    encrypted_value: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO vault_entries (id, service, key_type, encrypted_value, created_at, is_valid) VALUES (?, ?, ?, ?, ?, 1)"
    )
    .bind(id)
    .bind(service)
    .bind(key_type)
    .bind(encrypted_value)
    .bind(&now)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_vault_entry(pool: &SqlitePool, id: &str) -> Result<Option<VaultEntryRow>, sqlx::Error> {
    sqlx::query_as::<_, VaultEntryRow>("SELECT * FROM vault_entries WHERE id = ?")
        .bind(id)
        .fetch_optional(pool)
        .await
}

pub async fn list_vault_entries(pool: &SqlitePool) -> Result<Vec<VaultEntryRow>, sqlx::Error> {
    sqlx::query_as::<_, VaultEntryRow>("SELECT * FROM vault_entries ORDER BY service ASC")
        .fetch_all(pool)
        .await
}

pub async fn update_vault_last_used(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query("UPDATE vault_entries SET last_used = ? WHERE id = ?")
        .bind(&now)
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

pub async fn update_vault_validity(pool: &SqlitePool, id: &str, is_valid: bool) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query("UPDATE vault_entries SET is_valid = ?, last_verified = ? WHERE id = ?")
        .bind(is_valid as i64)
        .bind(&now)
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

pub async fn delete_vault_entry(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    sqlx::query("DELETE FROM vault_entries WHERE id = ?")
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

// ---------------------------------------------------------------------------
// Storage File Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct StorageFileRow {
    pub id: String,
    pub filename: String,
    pub path: String,
    pub size_bytes: i64,
    pub mime_type: String,
    pub created_by: String,
    pub created_at: String,
    pub modified_at: String,
    pub tags: String,
    pub is_deleted: i64,
}

pub async fn create_storage_file(
    pool: &SqlitePool,
    id: &str,
    filename: &str,
    path: &str,
    size_bytes: i64,
    mime_type: &str,
    created_by: &str,
    tags: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO storage_files (id, filename, path, size_bytes, mime_type, created_by, created_at, modified_at, tags, is_deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)"
    )
    .bind(id)
    .bind(filename)
    .bind(path)
    .bind(size_bytes)
    .bind(mime_type)
    .bind(created_by)
    .bind(&now)
    .bind(&now)
    .bind(tags)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_storage_file(pool: &SqlitePool, id: &str) -> Result<Option<StorageFileRow>, sqlx::Error> {
    sqlx::query_as::<_, StorageFileRow>("SELECT * FROM storage_files WHERE id = ? AND is_deleted = 0")
        .bind(id)
        .fetch_optional(pool)
        .await
}

pub async fn list_storage_files(pool: &SqlitePool, limit: i64) -> Result<Vec<StorageFileRow>, sqlx::Error> {
    sqlx::query_as::<_, StorageFileRow>(
        "SELECT * FROM storage_files WHERE is_deleted = 0 ORDER BY modified_at DESC LIMIT ?"
    )
    .bind(limit)
    .fetch_all(pool)
    .await
}

pub async fn soft_delete_storage_file(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query("UPDATE storage_files SET is_deleted = 1, modified_at = ? WHERE id = ?")
        .bind(&now)
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

// ---------------------------------------------------------------------------
// Memory Fact Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct MemoryFactRow {
    pub id: String,
    pub fact_type: String,
    pub content: String,
    pub confidence: f64,
    pub access_count: i64,
    pub created_at: String,
    pub last_accessed: String,
    pub source_conversation_id: String,
}

pub async fn create_memory_fact(
    pool: &SqlitePool,
    id: &str,
    fact_type: &str,
    content: &str,
    confidence: f64,
    source_conversation_id: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO memory_facts (id, fact_type, content, confidence, access_count, created_at, last_accessed, source_conversation_id) VALUES (?, ?, ?, ?, 0, ?, ?, ?)"
    )
    .bind(id)
    .bind(fact_type)
    .bind(content)
    .bind(confidence)
    .bind(&now)
    .bind(&now)
    .bind(source_conversation_id)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_memory_fact(pool: &SqlitePool, id: &str) -> Result<Option<MemoryFactRow>, sqlx::Error> {
    sqlx::query_as::<_, MemoryFactRow>("SELECT * FROM memory_facts WHERE id = ?")
        .bind(id)
        .fetch_optional(pool)
        .await
}

pub async fn search_memory_facts(
    pool: &SqlitePool,
    query: &str,
    fact_type: Option<&str>,
    limit: i64,
) -> Result<Vec<MemoryFactRow>, sqlx::Error> {
    let search_pattern = format!("%{}%", query);
    match fact_type {
        Some(ft) => {
            sqlx::query_as::<_, MemoryFactRow>(
                "SELECT * FROM memory_facts WHERE content LIKE ? AND fact_type = ? ORDER BY confidence DESC, access_count DESC LIMIT ?"
            )
            .bind(&search_pattern)
            .bind(ft)
            .bind(limit)
            .fetch_all(pool)
            .await
        }
        None => {
            sqlx::query_as::<_, MemoryFactRow>(
                "SELECT * FROM memory_facts WHERE content LIKE ? ORDER BY confidence DESC, access_count DESC LIMIT ?"
            )
            .bind(&search_pattern)
            .bind(limit)
            .fetch_all(pool)
            .await
        }
    }
}

pub async fn increment_fact_access(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "UPDATE memory_facts SET access_count = access_count + 1, last_accessed = ? WHERE id = ?"
    )
    .bind(&now)
    .bind(id)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn delete_memory_fact(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    sqlx::query("DELETE FROM memory_facts WHERE id = ?")
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

pub async fn list_memory_facts_by_type(
    pool: &SqlitePool,
    fact_type: &str,
    limit: i64,
) -> Result<Vec<MemoryFactRow>, sqlx::Error> {
    sqlx::query_as::<_, MemoryFactRow>(
        "SELECT * FROM memory_facts WHERE fact_type = ? ORDER BY confidence DESC LIMIT ?"
    )
    .bind(fact_type)
    .bind(limit)
    .fetch_all(pool)
    .await
}

// ---------------------------------------------------------------------------
// Trust Action Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct TrustActionRow {
    pub action_category: String,
    pub current_score: i64,
    pub required_approvals: i64,
    pub auto_execute: i64,
    pub total_executions: i64,
    pub successful_executions: i64,
    pub failed_executions: i64,
}

pub async fn get_trust_action(
    pool: &SqlitePool,
    category: &str,
) -> Result<Option<TrustActionRow>, sqlx::Error> {
    sqlx::query_as::<_, TrustActionRow>(
        "SELECT * FROM trust_actions WHERE action_category = ?"
    )
    .bind(category)
    .fetch_optional(pool)
    .await
}

pub async fn upsert_trust_action(
    pool: &SqlitePool,
    category: &str,
    score: i64,
    required_approvals: i64,
    auto_execute: bool,
) -> Result<(), sqlx::Error> {
    sqlx::query(
        "INSERT INTO trust_actions (action_category, current_score, required_approvals, auto_execute, total_executions, successful_executions, failed_executions) VALUES (?, ?, ?, ?, 0, 0, 0) ON CONFLICT(action_category) DO UPDATE SET current_score = ?, required_approvals = ?, auto_execute = ?"
    )
    .bind(category)
    .bind(score)
    .bind(required_approvals)
    .bind(auto_execute as i64)
    .bind(score)
    .bind(required_approvals)
    .bind(auto_execute as i64)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn record_trust_execution(
    pool: &SqlitePool,
    category: &str,
    success: bool,
    gain: i64,
    loss: i64,
) -> Result<(), sqlx::Error> {
    let existing = get_trust_action(pool, category).await?;
    match existing {
        Some(row) => {
            let new_score = if success {
                (row.current_score + gain).min(100)
            } else {
                (row.current_score - loss).max(0)
            };
            let new_total = row.total_executions + 1;
            let new_success = if success { row.successful_executions + 1 } else { row.successful_executions };
            let new_failed = if !success { row.failed_executions + 1 } else { row.failed_executions };
            let auto_exec = new_score >= 80;
            sqlx::query(
                "UPDATE trust_actions SET current_score = ?, total_executions = ?, successful_executions = ?, failed_executions = ?, auto_execute = ? WHERE action_category = ?"
            )
            .bind(new_score)
            .bind(new_total)
            .bind(new_success)
            .bind(new_failed)
            .bind(auto_exec as i64)
            .bind(category)
            .execute(pool)
            .await?;
        }
        None => {
            let initial_score = if success { 30i64 + gain } else { 30i64.saturating_sub(loss) };
            let auto_exec = initial_score >= 80;
            sqlx::query(
                "INSERT INTO trust_actions (action_category, current_score, required_approvals, auto_execute, total_executions, successful_executions, failed_executions) VALUES (?, ?, 1, ?, 1, ?, ?)"
            )
            .bind(category)
            .bind(initial_score)
            .bind(auto_exec as i64)
            .bind(if success { 1 } else { 0 })
            .bind(if success { 0 } else { 1 })
            .execute(pool)
            .await?;
        }
    }
    Ok(())
}

pub async fn list_trust_actions(pool: &SqlitePool) -> Result<Vec<TrustActionRow>, sqlx::Error> {
    sqlx::query_as::<_, TrustActionRow>("SELECT * FROM trust_actions ORDER BY action_category ASC")
        .fetch_all(pool)
        .await
}

// ---------------------------------------------------------------------------
// Model Usage Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct ModelUsageRow {
    pub id: String,
    pub model_id: String,
    pub task_type: String,
    pub tokens_used: i64,
    pub cost: f64,
    pub success: i64,
    pub created_at: String,
}

pub async fn record_model_usage(
    pool: &SqlitePool,
    id: &str,
    model_id: &str,
    task_type: &str,
    tokens_used: i64,
    cost: f64,
    success: bool,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    sqlx::query(
        "INSERT INTO model_usage (id, model_id, task_type, tokens_used, cost, success, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    .bind(id)
    .bind(model_id)
    .bind(task_type)
    .bind(tokens_used)
    .bind(cost)
    .bind(success as i64)
    .bind(&now)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_model_usage_stats(
    pool: &SqlitePool,
    model_id: &str,
    since: &str,
) -> Result<Vec<ModelUsageRow>, sqlx::Error> {
    sqlx::query_as::<_, ModelUsageRow>(
        "SELECT * FROM model_usage WHERE model_id = ? AND created_at >= ? ORDER BY created_at DESC"
    )
    .bind(model_id)
    .bind(since)
    .fetch_all(pool)
    .await
}

// ---------------------------------------------------------------------------
// Micro Agent Queries
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, serde::Serialize, sqlx::FromRow)]
pub struct MicroAgentRow {
    pub id: String,
    pub name: String,
    pub r#type: String,
    pub schedule: String,
    pub enabled: i64,
    pub llm_needed: i64,
    pub memory_limit_mb: i64,
    pub last_run: Option<String>,
    pub next_run: Option<String>,
    pub run_count: i64,
    pub error_count: i64,
}

pub async fn create_micro_agent(
    pool: &SqlitePool,
    id: &str,
    name: &str,
    agent_type: &str,
    schedule: &str,
    llm_needed: bool,
    memory_limit_mb: i64,
) -> Result<(), sqlx::Error> {
    sqlx::query(
        "INSERT INTO micro_agents (id, name, type, schedule, enabled, llm_needed, memory_limit_mb, run_count, error_count) VALUES (?, ?, ?, ?, 1, ?, ?, 0, 0)"
    )
    .bind(id)
    .bind(name)
    .bind(agent_type)
    .bind(schedule)
    .bind(llm_needed as i64)
    .bind(memory_limit_mb)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn get_micro_agent(pool: &SqlitePool, id: &str) -> Result<Option<MicroAgentRow>, sqlx::Error> {
    sqlx::query_as::<_, MicroAgentRow>("SELECT * FROM micro_agents WHERE id = ?")
        .bind(id)
        .fetch_optional(pool)
        .await
}

pub async fn list_micro_agents(pool: &SqlitePool) -> Result<Vec<MicroAgentRow>, sqlx::Error> {
    sqlx::query_as::<_, MicroAgentRow>("SELECT * FROM micro_agents ORDER BY name ASC")
        .fetch_all(pool)
        .await
}

pub async fn update_micro_agent_run(
    pool: &SqlitePool,
    id: &str,
    success: bool,
    next_run: &str,
) -> Result<(), sqlx::Error> {
    let now = Utc::now().to_rfc3339();
    if success {
        sqlx::query(
            "UPDATE micro_agents SET last_run = ?, next_run = ?, run_count = run_count + 1 WHERE id = ?"
        )
        .bind(&now)
        .bind(next_run)
        .bind(id)
        .execute(pool)
        .await?;
    } else {
        sqlx::query(
            "UPDATE micro_agents SET last_run = ?, next_run = ?, run_count = run_count + 1, error_count = error_count + 1 WHERE id = ?"
        )
        .bind(&now)
        .bind(next_run)
        .bind(id)
        .execute(pool)
        .await?;
    }
    Ok(())
}

pub async fn toggle_micro_agent(pool: &SqlitePool, id: &str, enabled: bool) -> Result<(), sqlx::Error> {
    sqlx::query("UPDATE micro_agents SET enabled = ? WHERE id = ?")
        .bind(enabled as i64)
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}

pub async fn delete_micro_agent(pool: &SqlitePool, id: &str) -> Result<(), sqlx::Error> {
    sqlx::query("DELETE FROM micro_agents WHERE id = ?")
        .bind(id)
        .execute(pool)
        .await?;
    Ok(())
}
