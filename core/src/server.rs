// =============================================================================
// NEXUS Core — Axum HTTP Server + WebSocket
// =============================================================================
// Configures and starts the Axum HTTP server with all routes, middleware,
// and WebSocket support.

use std::sync::Arc;

use axum::Router;
use tower_http::cors::CorsLayer;
use tower::ServiceBuilder;

use crate::config::AppConfig;
use crate::db::Database;
use crate::vault::{store::VaultStore, encryptor::VaultEncryptor};
use crate::model_router::{
    registry::ModelRegistry,
    window_tracker::WindowTracker,
    rate_limiter::RateLimiter,
    router::ModelRouter,
};
use crate::security::{
    guard::SecurityGuard,
    permissions::PermissionSystem,
    trust::TrustManager,
};
use crate::storage::drive::StorageDrive;
use crate::memory::{
    working::WorkingMemory,
    short_term::ShortTermMemory,
    long_term::LongTermMemory,
};
use crate::micro::factory::MicroAgentFactory;
use crate::router::{
    api::{AppState, build_router},
    middleware::{cors_layer, AuthState},
    ws::WsState,
};

/// Build and configure the Axum application.
pub fn build_app(state: AppState, config: &AppConfig) -> Router {
    let cors = cors_layer(&config.server.cors_origins);
    let auth_state = AuthState {
        jwt_secret: config.jwt.secret.clone(),
        jwt_issuer: config.jwt.issuer.clone(),
    };

    Router::new()
        .merge(build_router(state))
        .layer(
            ServiceBuilder::new()
                .layer(cors)
                .layer(axum::middleware::from_fn_with_state(auth_state, crate::router::middleware::auth_middleware))
                .layer(axum::middleware::from_fn(crate::router::middleware::logging_middleware))
        )
}

/// Initialize all application services and build the shared state.
pub async fn initialize_state(config: &AppConfig) -> Result<AppState, Box<dyn std::error::Error>> {
    // Database
    let database = Database::new(config).await?;
    crate::db::migrations::run_migrations(database.pool()).await?;
    let db = Arc::new(database);

    // Vault
    let key_bytes = config.vault_key_bytes()?;
    let encryptor = Arc::new(VaultEncryptor::new(key_bytes));
    let vault_store = Arc::new(VaultStore::new(db.pool.clone(), encryptor));

    // Model Router
    let registry = ModelRegistry::shared();
    let window_tracker = WindowTracker::shared();
    let rate_limiter = RateLimiter::shared();

    // Initialize window tracker and rate limiter from registry
    {
        let reg = registry.read().await;
        let mut tracker = window_tracker.write().await;
        tracker.init_from_registry(&reg);
        drop(tracker);

        let mut limiter = rate_limiter.write().await;
        for model in reg.list_all() {
            limiter.register(&model.model_id, model.rate_limit_per_min, model.rate_limit_per_day);
        }
    }

    let model_router = Arc::new(ModelRouter::new(
        registry.clone(),
        window_tracker.clone(),
        rate_limiter.clone(),
    ));

    // Security
    let security_guard = Arc::new(tokio::sync::RwLock::new(SecurityGuard::new(false)));
    let permission_system = Arc::new(tokio::sync::RwLock::new(PermissionSystem::new()));
    let trust_manager = Arc::new(TrustManager::new(db.pool.clone(), config.security.clone()));
    trust_manager.initialize().await?;

    // Storage
    let storage_drive = Arc::new(StorageDrive::new(db.pool.clone(), config.storage.clone()));
    storage_drive.initialize().await?;

    // Memory
    let working_memory = WorkingMemory::shared(10000);
    let short_term_memory = Arc::new(ShortTermMemory::with_default_retention(db.pool.clone()));
    let long_term_memory = Arc::new(LongTermMemory::with_defaults(db.pool.clone()));

    // Micro Agents
    let micro_factory = Arc::new(MicroAgentFactory::new(db.pool.clone()));
    micro_factory.seed_builtin_agents().await?;

    // WebSocket
    let ws_state = WsState::new();

    Ok(AppState {
        db,
        vault_store,
        registry,
        window_tracker,
        rate_limiter,
        model_router,
        security_guard,
        permission_system,
        trust_manager,
        storage_drive,
        working_memory,
        short_term_memory,
        long_term_memory,
        micro_factory,
        ws_state,
        jwt_secret: config.jwt.secret.clone(),
        jwt_issuer: config.jwt.issuer.clone(),
        jwt_expiration_secs: config.jwt.expiration_secs,
        admin_username: std::env::var("NEXUS_ADMIN_USERNAME")
            .unwrap_or_else(|_| "admin".to_string()),
        admin_password_hash: {
            let password = std::env::var("NEXUS_ADMIN_PASSWORD")
                .unwrap_or_else(|_| {
                    eprintln!("WARNING: NEXUS_ADMIN_PASSWORD not set. Using insecure default.");
                    eprintln!("       Set NEXUS_ADMIN_PASSWORD for proper authentication.");
                    "changeme".to_string()
                });
            // Generate a random salt and hash the password
            let salt = uuid::Uuid::new_v4().to_string();
            format!("{}:{}", salt, crate::router::api::hash_password(&password, &salt))
        },
    })
}

/// Start the HTTP server.
pub async fn start(config: AppConfig) -> Result<(), Box<dyn std::error::Error>> {
    let bind_addr = config.bind_addr();
    let state = initialize_state(&config).await?;

    let app = build_app(state, &config);

    let listener = tokio::net::TcpListener::bind(&bind_addr).await?;
    tracing::info!("NEXUS Core server starting on {}", bind_addr);

    axum::serve(listener, app).await?;

    Ok(())
}
