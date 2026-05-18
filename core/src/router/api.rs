// =============================================================================
// NEXUS Core — REST API Routes
// =============================================================================
// Defines all REST API endpoints for the NEXUS Core service.

use axum::{
    extract::{Path, Query, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post, put},
    Json, Router,
};
use base64::engine::Engine;
use serde::Deserialize;
use std::sync::Arc;

use crate::db::{Database, queries};
use crate::vault::{store::VaultStore, detector};
use crate::model_router::{registry::ModelRegistry, window_tracker::WindowTracker, rate_limiter::RateLimiter, router::ModelRouter};
use crate::security::{guard::SecurityGuard, permissions::PermissionSystem, trust::TrustManager};
use crate::storage::drive::StorageDrive;
use crate::memory::{working::WorkingMemory, short_term::ShortTermMemory, long_term::LongTermMemory};
use crate::micro::factory::MicroAgentFactory;
use crate::router::ws::WsState;
use crate::shared::types::*;

/// The complete application state shared across all handlers.
#[derive(Debug, Clone)]
pub struct AppState {
    pub db: Arc<Database>,
    pub vault_store: Arc<VaultStore>,
    pub registry: Arc<tokio::sync::RwLock<ModelRegistry>>,
    pub window_tracker: Arc<tokio::sync::RwLock<WindowTracker>>,
    pub rate_limiter: Arc<tokio::sync::RwLock<RateLimiter>>,
    pub model_router: Arc<ModelRouter>,
    pub security_guard: Arc<tokio::sync::RwLock<SecurityGuard>>,
    pub permission_system: Arc<tokio::sync::RwLock<PermissionSystem>>,
    pub trust_manager: Arc<TrustManager>,
    pub storage_drive: Arc<StorageDrive>,
    pub working_memory: Arc<tokio::sync::RwLock<WorkingMemory>>,
    pub short_term_memory: Arc<ShortTermMemory>,
    pub long_term_memory: Arc<LongTermMemory>,
    pub micro_factory: Arc<MicroAgentFactory>,
    pub ws_state: WsState,
    pub jwt_secret: String,
    pub jwt_issuer: String,
    pub jwt_expiration_secs: u64,
    /// Admin credentials for authentication (from NEXUS_ADMIN_USERNAME / NEXUS_ADMIN_PASSWORD)
    pub admin_username: String,
    pub admin_password_hash: String,
}

/// Build the complete API router.
pub fn build_router(state: AppState) -> Router {
    Router::new()
        // Health & Status
        .route("/api/health", get(health_check))
        .route("/api/status", get(system_status))
        // Auth
        .route("/api/auth/login", post(login))
        .route("/api/auth/register", post(register))
        // Conversations
        .route("/api/conversations", get(list_conversations).post(create_conversation))
        .route("/api/conversations/{id}", get(get_conversation).delete(delete_conversation))
        .route("/api/conversations/{id}/messages", get(get_messages).post(add_message))
        // Tasks
        .route("/api/tasks", get(list_tasks).post(create_task))
        .route("/api/tasks/{id}", get(get_task))
        .route("/api/tasks/{id}/status", put(update_task_status))
        // Agents
        .route("/api/agents", get(list_agents).post(register_agent))
        .route("/api/agents/{id}", get(get_agent).delete(remove_agent))
        .route("/api/agents/{id}/status", put(update_agent_status_route))
        .route("/api/agents/{id}/heartbeat", post(agent_heartbeat))
        // Vault
        .route("/api/vault", get(list_vault).post(store_vault_entry))
        .route("/api/vault/{id}", get(get_vault_entry).delete(delete_vault_entry))
        .route("/api/vault/{id}/decrypt", post(decrypt_vault_entry))
        .route("/api/vault/{id}/verify", post(verify_vault_entry))
        .route("/api/vault/detect", post(detect_keys))
        .route("/api/vault/services", get(list_vault_services))
        // Model Router
        .route("/api/models", get(list_models))
        .route("/api/models/{id}", get(get_model))
        .route("/api/models/{id}/status", get(get_model_status))
        .route("/api/models/route", post(route_task))
        .route("/api/models/windows", get(get_all_windows))
        .route("/api/models/rate-limits", get(get_rate_limits))
        // Security
        .route("/api/security/scan", post(scan_command))
        .route("/api/security/permissions", get(list_permissions))
        .route("/api/security/trust", get(list_trust))
        .route("/api/security/trust/{category}/success", post(record_trust_success))
        .route("/api/security/trust/{category}/failure", post(record_trust_failure))
        // Storage
        .route("/api/storage/files", get(list_files).post(upload_file))
        .route("/api/storage/files/{id}", get(get_file_info).delete(delete_file))
        .route("/api/storage/stats", get(get_storage_stats))
        // Memory
        .route("/api/memory/working/{key}", get(get_working_memory).put(set_working_memory).delete(delete_working_memory))
        .route("/api/memory/short-term", get(get_short_term_summaries))
        .route("/api/memory/long-term", get(search_long_term).post(store_long_term_fact))
        .route("/api/memory/long-term/{id}", get(get_long_term_fact).delete(delete_long_term_fact))
        .route("/api/memory/stats", get(get_memory_stats))
        // Micro Agents
        .route("/api/micro", get(list_micro_agents))
        .route("/api/micro/{id}/start", post(start_micro_agent))
        .route("/api/micro/{id}/stop", post(stop_micro_agent))
        .route("/api/micro/{id}/toggle", post(toggle_micro_agent))
        // WebSocket
        .route("/ws", get(crate::router::ws::ws_handler))
        .with_state(state)
}

// ===========================================================================
// Health & Status Handlers
// ===========================================================================

async fn health_check(State(state): State<AppState>) -> impl IntoResponse {
    match state.db.health_check().await {
        Ok(()) => Json(serde_json::json!({
            "status": "healthy",
            "database": "connected",
            "timestamp": chrono::Utc::now().to_rfc3339(),
        })),
        Err(e) => Json(serde_json::json!({
            "status": "unhealthy",
            "database": format!("error: {}", e),
            "timestamp": chrono::Utc::now().to_rfc3339(),
        })),
    }
}

async fn system_status(State(state): State<AppState>) -> impl IntoResponse {
    let registry = state.registry.read().await;
    let model_count = registry.count();
    let available_count = registry.available_count();
    drop(registry);

    let micro_status = state.micro_factory.list_status().await.unwrap_or_default();

    Json(serde_json::json!({
        "status": "operational",
        "models": {
            "total": model_count,
            "available": available_count,
        },
        "micro_agents": {
            "total": micro_status.len(),
            "running": micro_status.iter().filter(|a| a.running).count(),
        },
        "timestamp": chrono::Utc::now().to_rfc3339(),
    }))
}

// ===========================================================================
// Auth Handlers
// ===========================================================================

#[derive(Debug, Deserialize)]
struct LoginRequest {
    username: String,
    password: String,
}

async fn login(
    State(state): State<AppState>,
    Json(req): Json<LoginRequest>,
) -> impl IntoResponse {
    // Verify credentials against configured admin credentials
    if req.username != state.admin_username
        || !verify_password(&req.password, &state.admin_password_hash)
    {
        tracing::warn!(username = %req.username, "Failed login attempt — invalid credentials");
        return (
            StatusCode::UNAUTHORIZED,
            Json(serde_json::json!({"error": "Invalid username or password"})),
        )
            .into_response();
    }

    let token = crate::router::middleware::generate_token(
        &state.jwt_secret,
        &state.jwt_issuer,
        &req.username,
        "admin",
        state.jwt_expiration_secs,
    );

    match token {
        Ok(t) => Json(serde_json::json!({
            "token": t,
            "token_type": "Bearer",
            "expires_in": state.jwt_expiration_secs,
        }))
        .into_response(),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(serde_json::json!({"error": e})),
        )
            .into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct RegisterRequest {
    username: String,
    password: String,
    email: Option<String>,
}

async fn register(
    State(_state): State<AppState>,
    Json(_req): Json<RegisterRequest>,
) -> impl IntoResponse {
    // Registration is disabled by default. Admin credentials are configured
    // via NEXUS_ADMIN_USERNAME and NEXUS_ADMIN_PASSWORD environment variables.
    // To enable registration in the future, implement a users table with
    // Argon2 password hashing and an admin-only invite system.
    (
        StatusCode::FORBIDDEN,
        Json(serde_json::json!({
            "error": "Registration is disabled. Admin credentials are configured via environment variables."
        })),
    )
        .into_response()
}

// ===========================================================================
// Conversation Handlers
// ===========================================================================

#[derive(Debug, Deserialize)]
struct ListQuery {
    limit: Option<i64>,
}

#[derive(Debug, Deserialize)]
struct TaskListQuery {
    limit: Option<i64>,
    status: Option<String>,
}

async fn list_conversations(
    State(state): State<AppState>,
    Query(query): Query<ListQuery>,
) -> impl IntoResponse {
    let limit = query.limit.unwrap_or(50);
    match queries::list_conversations(state.db.pool(), limit).await {
        Ok(conversations) => Json(serde_json::json!({"conversations": conversations})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct CreateConversationRequest {
    title: String,
    metadata: Option<serde_json::Value>,
}

async fn create_conversation(
    State(state): State<AppState>,
    Json(req): Json<CreateConversationRequest>,
) -> impl IntoResponse {
    let id = uuid::Uuid::new_v4().to_string();
    let metadata = req.metadata
        .map(|v| serde_json::to_string(&v).unwrap_or_else(|_| "{}".to_string()))
        .unwrap_or_else(|| "{}".to_string());

    match queries::create_conversation(state.db.pool(), &id, &req.title, &metadata).await {
        Ok(()) => (StatusCode::CREATED, Json(serde_json::json!({"id": id}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_conversation(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::get_conversation(state.db.pool(), &id).await {
        Ok(Some(conversation)) => Json(serde_json::json!(conversation)).into_response(),
        Ok(None) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Not found"}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn delete_conversation(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::delete_conversation(state.db.pool(), &id).await {
        Ok(()) => Json(serde_json::json!({"deleted": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_messages(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::get_conversation_messages(state.db.pool(), &id).await {
        Ok(messages) => Json(serde_json::json!({"messages": messages})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct AddMessageRequest {
    role: String,
    content: String,
    model_used: Option<String>,
    tokens: Option<i64>,
}

async fn add_message(
    State(state): State<AppState>,
    Path(conversation_id): Path<String>,
    Json(req): Json<AddMessageRequest>,
) -> impl IntoResponse {
    let id = uuid::Uuid::new_v4().to_string();
    match queries::add_message(
        state.db.pool(),
        &id,
        &conversation_id,
        &req.role,
        &req.content,
        &req.model_used.unwrap_or_default(),
        req.tokens.unwrap_or(0),
    )
    .await
    {
        Ok(()) => (StatusCode::CREATED, Json(serde_json::json!({"id": id}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

// ===========================================================================
// Task Handlers
// ===========================================================================

async fn list_tasks(
    State(state): State<AppState>,
    Query(query): Query<TaskListQuery>,
) -> impl IntoResponse {
    let limit = query.limit.unwrap_or(50);
    match query.status {
        Some(status) => {
            match queries::list_tasks_by_status(state.db.pool(), &status, limit).await {
                Ok(tasks) => Json(serde_json::json!({"tasks": tasks})).into_response(),
                Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
            }
        }
        None => {
            // No status filter — list all tasks
            match queries::list_tasks(state.db.pool(), limit).await {
                Ok(tasks) => Json(serde_json::json!({"tasks": tasks})).into_response(),
                Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
            }
        }
    }
}

#[derive(Debug, Deserialize)]
struct CreateTaskRequest {
    task_type: String,
    prompt: String,
    parent_id: Option<String>,
    agent_id: Option<String>,
}

async fn create_task(
    State(state): State<AppState>,
    Json(req): Json<CreateTaskRequest>,
) -> impl IntoResponse {
    let id = uuid::Uuid::new_v4().to_string();
    match queries::create_task(
        state.db.pool(),
        &id,
        req.parent_id.as_deref(),
        &req.task_type,
        &req.prompt,
        "queued",
        &req.agent_id.unwrap_or_default(),
    )
    .await
    {
        Ok(()) => {
            state.ws_state.broadcast("task_created", serde_json::json!({"id": id}));
            (StatusCode::CREATED, Json(serde_json::json!({"id": id}))).into_response()
        }
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_task(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::get_task(state.db.pool(), &id).await {
        Ok(Some(task)) => Json(serde_json::json!(task)).into_response(),
        Ok(None) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Not found"}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct UpdateTaskStatusRequest {
    status: String,
    result: Option<String>,
    model_used: Option<String>,
}

async fn update_task_status(
    State(state): State<AppState>,
    Path(id): Path<String>,
    Json(req): Json<UpdateTaskStatusRequest>,
) -> impl IntoResponse {
    match queries::update_task_status(
        state.db.pool(),
        &id,
        &req.status,
        req.result.as_deref(),
        &req.model_used.unwrap_or_default(),
    )
    .await
    {
        Ok(()) => {
            state.ws_state.broadcast("task_updated", serde_json::json!({"id": id, "status": req.status}));
            Json(serde_json::json!({"updated": true})).into_response()
        }
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

// ===========================================================================
// Agent Handlers
// ===========================================================================

async fn list_agents(State(state): State<AppState>) -> impl IntoResponse {
    match queries::list_agents(state.db.pool()).await {
        Ok(agents) => Json(serde_json::json!({"agents": agents})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct RegisterAgentRequest {
    agent_type: String,
    config: Option<serde_json::Value>,
}

async fn register_agent(
    State(state): State<AppState>,
    Json(req): Json<RegisterAgentRequest>,
) -> impl IntoResponse {
    let id = uuid::Uuid::new_v4().to_string();
    let config = serde_json::to_string(&req.config).unwrap_or_else(|_| "{}".to_string());
    match queries::register_agent(state.db.pool(), &id, &req.agent_type, &config).await {
        Ok(()) => {
            state.ws_state.broadcast("agent_registered", serde_json::json!({"id": id}));
            (StatusCode::CREATED, Json(serde_json::json!({"id": id}))).into_response()
        }
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_agent(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::get_agent(state.db.pool(), &id).await {
        Ok(Some(agent)) => Json(serde_json::json!(agent)).into_response(),
        Ok(None) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Not found"}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn remove_agent(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::delete_agent(state.db.pool(), &id).await {
        Ok(()) => Json(serde_json::json!({"deleted": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct UpdateAgentStatusRequest {
    status: String,
}

async fn update_agent_status_route(
    State(state): State<AppState>,
    Path(id): Path<String>,
    Json(req): Json<UpdateAgentStatusRequest>,
) -> impl IntoResponse {
    match queries::update_agent_status(state.db.pool(), &id, &req.status).await {
        Ok(()) => Json(serde_json::json!({"updated": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn agent_heartbeat(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match queries::update_agent_status(state.db.pool(), &id, "idle").await {
        Ok(()) => Json(serde_json::json!({"heartbeat": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

// ===========================================================================
// Vault Handlers
// ===========================================================================

async fn list_vault(State(state): State<AppState>) -> impl IntoResponse {
    match state.vault_store.list_all().await {
        Ok(entries) => Json(serde_json::json!({"entries": entries})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct StoreVaultRequest {
    service: String,
    key_type: String,
    value: String,
}

async fn store_vault_entry(
    State(state): State<AppState>,
    Json(req): Json<StoreVaultRequest>,
) -> impl IntoResponse {
    match state.vault_store.store(&req.service, &req.key_type, &req.value).await {
        Ok(id) => (StatusCode::CREATED, Json(serde_json::json!({"id": id}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_vault_entry(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.vault_store.retrieve(&id).await {
        Ok(entry) => Json(serde_json::json!(entry)).into_response(),
        Err(e) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn delete_vault_entry(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.vault_store.delete(&id).await {
        Ok(()) => Json(serde_json::json!({"deleted": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn decrypt_vault_entry(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.vault_store.decrypt_value(&id).await {
        Ok(value) => Json(serde_json::json!({"value": value})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct VerifyVaultRequest {
    is_valid: bool,
}

async fn verify_vault_entry(
    State(state): State<AppState>,
    Path(id): Path<String>,
    Json(req): Json<VerifyVaultRequest>,
) -> impl IntoResponse {
    match state.vault_store.verify(&id, req.is_valid).await {
        Ok(()) => Json(serde_json::json!({"verified": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct DetectKeysRequest {
    text: String,
}

async fn detect_keys(
    Json(req): Json<DetectKeysRequest>,
) -> impl IntoResponse {
    let detections = detector::detect_keys(&req.text);
    Json(serde_json::json!({"detections": detections}))
}

async fn list_vault_services() -> impl IntoResponse {
    let services = detector::list_services();
    Json(serde_json::json!({"services": services}))
}

// ===========================================================================
// Model Router Handlers
// ===========================================================================

async fn list_models(State(state): State<AppState>) -> impl IntoResponse {
    let registry = state.registry.read().await;
    let models: Vec<&ModelInfo> = registry.list_all();
    Json(serde_json::json!({"models": models}))
}

async fn get_model(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    let registry = state.registry.read().await;
    match registry.get(&id) {
        Some(model) => Json(serde_json::json!(model)).into_response(),
        None => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Model not found"}))).into_response(),
    }
}

async fn get_model_status(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    let mut tracker = state.window_tracker.write().await;
    match tracker.get_status(&id) {
        Some(status) => Json(serde_json::json!(status)).into_response(),
        None => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Model not tracked"}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct RouteTaskRequest {
    task_type: String,
    preferred_model: Option<String>,
    queue_if_unavailable: Option<bool>,
}

async fn route_task(
    State(state): State<AppState>,
    Json(req): Json<RouteTaskRequest>,
) -> impl IntoResponse {
    let task_type = match parse_task_type(&req.task_type) {
        Some(t) => t,
        None => return (StatusCode::BAD_REQUEST, Json(serde_json::json!({"error": "Invalid task type"}))).into_response(),
    };

    let decision = if req.queue_if_unavailable.unwrap_or(false) {
        state.model_router.route_or_queue(&task_type, req.preferred_model.as_deref()).await
    } else {
        state.model_router.route(&task_type, req.preferred_model.as_deref()).await
    };

    Json(serde_json::json!(decision)).into_response()
}

async fn get_all_windows(State(state): State<AppState>) -> impl IntoResponse {
    let mut tracker = state.window_tracker.write().await;
    let statuses = tracker.get_all_status();
    Json(serde_json::json!({"windows": statuses}))
}

async fn get_rate_limits(State(state): State<AppState>) -> impl IntoResponse {
    let mut limiter = state.rate_limiter.write().await;
    let statuses = limiter.list_status();
    Json(serde_json::json!({"rate_limits": statuses}))
}

// ===========================================================================
// Security Handlers
// ===========================================================================

#[derive(Debug, Deserialize)]
struct ScanCommandRequest {
    command: String,
    strict: Option<bool>,
}

async fn scan_command(
    State(state): State<AppState>,
    Json(req): Json<ScanCommandRequest>,
) -> impl IntoResponse {
    let mut guard = state.security_guard.write().await;
    if req.strict.unwrap_or(false) {
        guard.set_strict_mode(true);
    }
    let result = guard.scan(&req.command);
    Json(serde_json::json!(result))
}

async fn list_permissions(State(state): State<AppState>) -> impl IntoResponse {
    let system = state.permission_system.read().await;
    let rules = system.list_rules();
    Json(serde_json::json!({"permissions": rules}))
}

async fn list_trust(State(state): State<AppState>) -> impl IntoResponse {
    let actions = state.trust_manager.list_all().await;
    Json(serde_json::json!({"trust_actions": actions}))
}

async fn record_trust_success(
    State(state): State<AppState>,
    Path(category): Path<String>,
) -> impl IntoResponse {
    match state.trust_manager.record_success(&category).await {
        Ok(()) => Json(serde_json::json!({"recorded": true, "result": "success"})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn record_trust_failure(
    State(state): State<AppState>,
    Path(category): Path<String>,
) -> impl IntoResponse {
    match state.trust_manager.record_failure(&category).await {
        Ok(()) => Json(serde_json::json!({"recorded": true, "result": "failure"})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

// ===========================================================================
// Storage Handlers
// ===========================================================================

async fn list_files(
    State(state): State<AppState>,
    Query(query): Query<ListQuery>,
) -> impl IntoResponse {
    let limit = query.limit.unwrap_or(100);
    match state.storage_drive.list_files(limit).await {
        Ok(files) => Json(serde_json::json!({"files": files})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct UploadFileRequest {
    filename: String,
    path: String,
    content: String, // Base64-encoded content
    mime_type: Option<String>,
    created_by: Option<String>,
    tags: Option<Vec<String>>,
}

async fn upload_file(
    State(state): State<AppState>,
    Json(req): Json<UploadFileRequest>,
) -> impl IntoResponse {
    let content: Vec<u8> = match base64::engine::general_purpose::STANDARD.decode(req.content.clone()) {
        Ok(c) => c,
        Err(e) => return (StatusCode::BAD_REQUEST, Json(serde_json::json!({"error": format!("Invalid base64: {}", e)}))).into_response(),
    };

    let tags = req.tags.unwrap_or_default();
    let mime_type = req.mime_type.unwrap_or_else(|| "application/octet-stream".to_string());
    let created_by = req.created_by.unwrap_or_else(|| "api".to_string());

    match state.storage_drive.write_file(
        &req.filename,
        &req.path,
        &content,
        &mime_type,
        &created_by,
        &tags,
    )
    .await
    {
        Ok(file) => (StatusCode::CREATED, Json(serde_json::json!(file))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_file_info(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.storage_drive.get_file_info(&id).await {
        Ok(file) => Json(serde_json::json!(file)).into_response(),
        Err(e) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn delete_file(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.storage_drive.delete_file(&id).await {
        Ok(()) => Json(serde_json::json!({"deleted": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_storage_stats(State(state): State<AppState>) -> impl IntoResponse {
    match state.storage_drive.get_stats().await {
        Ok(stats) => Json(serde_json::json!(stats)).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

// ===========================================================================
// Memory Handlers
// ===========================================================================

async fn get_working_memory(
    State(state): State<AppState>,
    Path(key): Path<String>,
) -> impl IntoResponse {
    let mut wm = state.working_memory.write().await;
    match wm.get(&key) {
        Some(value) => Json(serde_json::json!({"key": key, "value": value})).into_response(),
        None => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Key not found"}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct SetWorkingMemoryRequest {
    value: serde_json::Value,
    expires_in_secs: Option<u64>,
}

async fn set_working_memory(
    State(state): State<AppState>,
    Path(key): Path<String>,
    Json(req): Json<SetWorkingMemoryRequest>,
) -> impl IntoResponse {
    let mut wm = state.working_memory.write().await;
    match req.expires_in_secs {
        Some(secs) => wm.set_with_expiry(&key, req.value, secs),
        None => wm.set(&key, req.value),
    }
    Json(serde_json::json!({"set": true, "key": key}))
}

async fn delete_working_memory(
    State(state): State<AppState>,
    Path(key): Path<String>,
) -> impl IntoResponse {
    let mut wm = state.working_memory.write().await;
    match wm.remove(&key) {
        Some(_) => Json(serde_json::json!({"deleted": true})).into_response(),
        None => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Key not found"}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct ShortTermQuery {
    days: Option<i64>,
}

async fn get_short_term_summaries(
    State(state): State<AppState>,
    Query(query): Query<ShortTermQuery>,
) -> impl IntoResponse {
    let days = query.days.unwrap_or(7);
    match state.short_term_memory.get_recent_summaries(days).await {
        Ok(summaries) => Json(serde_json::json!({"summaries": summaries})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct SearchLongTermRequest {
    query: String,
    fact_type: Option<String>,
    limit: Option<i64>,
}

async fn search_long_term(
    State(state): State<AppState>,
    Query(query): Query<SearchLongTermRequest>,
) -> impl IntoResponse {
    let limit = query.limit.unwrap_or(20);
    let result = if let Some(ft) = &query.fact_type {
        let fact_type = parse_fact_type_api(ft);
        state.long_term_memory.search_by_type(&fact_type, &query.query, limit).await
    } else {
        state.long_term_memory.search(&query.query, limit).await
    };

    match result {
        Ok(facts) => Json(serde_json::json!({"facts": facts})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct StoreLongTermRequest {
    fact_type: String,
    content: String,
    confidence: Option<f64>,
    source_conversation_id: Option<String>,
}

async fn store_long_term_fact(
    State(state): State<AppState>,
    Json(req): Json<StoreLongTermRequest>,
) -> impl IntoResponse {
    let fact_type = parse_fact_type_api(&req.fact_type);
    let confidence = req.confidence.unwrap_or(0.7);
    let source = req.source_conversation_id.unwrap_or_default();

    match state.long_term_memory.store_fact(fact_type, &req.content, confidence, &source).await {
        Ok(id) => (StatusCode::CREATED, Json(serde_json::json!({"id": id}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_long_term_fact(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.long_term_memory.get_fact(&id).await {
        Ok(Some(fact)) => Json(serde_json::json!(fact)).into_response(),
        Ok(None) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Not found"}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn delete_long_term_fact(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.long_term_memory.delete_fact(&id).await {
        Ok(()) => Json(serde_json::json!({"deleted": true})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn get_memory_stats(State(state): State<AppState>) -> impl IntoResponse {
    let wm = state.working_memory.read().await;
    let working_count = wm.len();
    drop(wm);

    let stm_stats = state.short_term_memory.get_stats().await.unwrap_or_else(|_| crate::memory::short_term::ShortTermMemoryStats {
        total_entries: 0,
        retention_days: 7,
    });

    let ltm_stats = state.long_term_memory.get_stats().await.unwrap_or_else(|_| crate::memory::long_term::LongTermMemoryStats {
        total_facts: 0,
        avg_confidence: 0.0,
        min_confidence_threshold: 0.1,
    });

    Json(serde_json::json!({
        "working": {"entries": working_count},
        "short_term": stm_stats,
        "long_term": ltm_stats,
    }))
}

// ===========================================================================
// Micro Agent Handlers
// ===========================================================================

async fn list_micro_agents(State(state): State<AppState>) -> impl IntoResponse {
    match state.micro_factory.list_status().await {
        Ok(agents) => Json(serde_json::json!({"agents": agents})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn start_micro_agent(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    // Get agent config from DB
    match queries::get_micro_agent(state.db.pool(), &id).await {
        Ok(Some(row)) => {
            let config = MicroAgentConfig {
                id: row.id,
                name: row.name,
                agent_type: parse_micro_agent_type(&row.r#type),
                schedule: row.schedule,
                enabled: row.enabled != 0,
                llm_needed: row.llm_needed != 0,
                memory_limit_mb: row.memory_limit_mb as u32,
                last_run: row.last_run.unwrap_or_default(),
                next_run: row.next_run.unwrap_or_default(),
                run_count: row.run_count as u32,
                error_count: row.error_count as u32,
            };
            match state.micro_factory.spawn(config).await {
                Ok(id) => Json(serde_json::json!({"started": true, "id": id})).into_response(),
                Err(e) => (StatusCode::CONFLICT, Json(serde_json::json!({"error": e}))).into_response(),
            }
        }
        Ok(None) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": "Agent not found"}))).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

async fn stop_micro_agent(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> impl IntoResponse {
    match state.micro_factory.stop(&id).await {
        Ok(()) => Json(serde_json::json!({"stopped": true, "id": id})).into_response(),
        Err(e) => (StatusCode::NOT_FOUND, Json(serde_json::json!({"error": e}))).into_response(),
    }
}

#[derive(Debug, Deserialize)]
struct ToggleMicroAgentRequest {
    enabled: bool,
}

async fn toggle_micro_agent(
    State(state): State<AppState>,
    Path(id): Path<String>,
    Json(req): Json<ToggleMicroAgentRequest>,
) -> impl IntoResponse {
    match state.micro_factory.toggle(&id, req.enabled).await {
        Ok(()) => Json(serde_json::json!({"toggled": true, "id": id, "enabled": req.enabled})).into_response(),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(serde_json::json!({"error": e.to_string()}))).into_response(),
    }
}

// ===========================================================================
// Helper Functions
// ===========================================================================

fn parse_task_type(s: &str) -> Option<TaskType> {
    match s {
        "code" => Some(TaskType::Code),
        "research" => Some(TaskType::Research),
        "analysis" => Some(TaskType::Analysis),
        "creative" => Some(TaskType::Creative),
        "scraping" => Some(TaskType::Scraping),
        "monitoring" => Some(TaskType::Monitoring),
        "tool_creation" => Some(TaskType::ToolCreation),
        "skill_creation" => Some(TaskType::SkillCreation),
        "general" => Some(TaskType::General),
        _ => None,
    }
}

fn parse_fact_type_api(s: &str) -> FactType {
    match s {
        "preference" => FactType::Preference,
        "pattern" => FactType::Pattern,
        "relationship" => FactType::Relationship,
        "context" => FactType::Context,
        "skill" => FactType::Skill,
        _ => FactType::Context,
    }
}

fn parse_micro_agent_type(s: &str) -> MicroAgentType {
    match s {
        "dailybriefing" | "daily_briefing" => MicroAgentType::DailyBriefing,
        "healthmonitor" | "health_monitor" => MicroAgentType::HealthMonitor,
        "cronrunner" | "cron_runner" => MicroAgentType::CronRunner,
        "scriptwriter" | "script_writer" => MicroAgentType::ScriptWriter,
        "workflowengine" | "workflow_engine" => MicroAgentType::WorkflowEngine,
        "logwatcher" | "log_watcher" => MicroAgentType::LogWatcher,
        "costtracker" | "cost_tracker" => MicroAgentType::CostTracker,
        "backupmanager" | "backup_manager" => MicroAgentType::BackupManager,
        "securityscanner" | "security_scanner" => MicroAgentType::SecurityScanner,
        "emailprocessor" | "email_processor" => MicroAgentType::EmailProcessor,
        "syncagent" | "sync_agent" => MicroAgentType::SyncAgent,
        "metriccollector" | "metric_collector" => MicroAgentType::MetricCollector,
        "updatechecker" | "update_checker" => MicroAgentType::UpdateChecker,
        "memorypruner" | "memory_pruner" => MicroAgentType::MemoryPruner,
        _ => MicroAgentType::Custom,
    }
}

// ===========================================================================
// Password Hashing Helpers
// ===========================================================================

/// Hash a password using SHA-256 with a salt.
/// For production, replace with Argon2 (requires argon2 crate).
/// This uses a simple but effective approach: SHA-256(salt || password).
pub fn hash_password(password: &str, salt: &str) -> String {
    use sha2::{Sha256, Digest};
    let mut hasher = Sha256::new();
    hasher.update(salt.as_bytes());
    hasher.update(password.as_bytes());
    hex::encode(hasher.finalize())
}

/// Verify a password against a stored hash.
/// The admin_password_hash is stored as "salt:hash" format.
/// Note: For production, use Argon2 with constant-time comparison (subtle crate).
fn verify_password(password: &str, stored_hash: &str) -> bool {
    let parts: Vec<&str> = stored_hash.splitn(2, ':').collect();
    if parts.len() != 2 {
        tracing::error!("Invalid password hash format — expected salt:hash");
        return false;
    }
    let salt = parts[0];
    let expected_hash = parts[1];
    let computed = hash_password(password, salt);
    // Compare hashes byte-by-byte in constant time
    let computed_bytes = hex::decode(&computed).unwrap_or_default();
    let expected_bytes = hex::decode(expected_hash).unwrap_or_default();
    if computed_bytes.len() != expected_bytes.len() {
        return false;
    }
    let mut result = 0u8;
    for (a, b) in computed_bytes.iter().zip(expected_bytes.iter()) {
        result |= a ^ b;
    }
    result == 0
}
