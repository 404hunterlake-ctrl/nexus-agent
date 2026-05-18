// =============================================================================
// NEXUS Core — Entry Point
// =============================================================================
// Starts all services: HTTP server, IPC socket, and micro agent scheduler.

mod shared;
mod config;
mod server;
mod router;
mod vault;
mod model_router;
mod security;
mod micro;
mod db;
mod storage;
mod memory;
mod ipc;

use tracing_subscriber::{fmt, EnvFilter};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Initialize tracing/logging
    fmt()
        .with_env_filter(
            EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| EnvFilter::new("nexus_core=info,tower_http=info")),
        )
        .init();

    tracing::info!("╔══════════════════════════════════════════════════╗");
    tracing::info!("║            NEXUS CORE — Starting Up              ║");
    tracing::info!("║     Multi-AI Agent Platform · Central Nervous    ║");
    tracing::info!("║               System v0.1.0                      ║");
    tracing::info!("╚══════════════════════════════════════════════════╝");

    // Load configuration from environment
    let config = config::AppConfig::from_env();
    tracing::info!(bind_addr = %config.bind_addr(), "Configuration loaded");

    // Start the IPC socket server in a background task
    let ipc_socket_path = config.ipc.socket_path.clone();
    let ipc_handle = tokio::spawn(async move {
        let ipc_server = ipc::socket::IpcSocketServer::new(&ipc_socket_path);
        tracing::info!(socket_path = %ipc_socket_path, "Starting IPC socket server");
        if let Err(e) = ipc_server.start().await {
            tracing::error!(error = %e, "IPC socket server failed");
        }
    });

    // Initialize application state
    let state = server::initialize_state(&config).await?;

    // Spawn enabled micro agents
    let factory = state.micro_factory.clone();
    tokio::spawn(async move {
        // Small delay to let the server start first
        tokio::time::sleep(std::time::Duration::from_secs(2)).await;
        tracing::info!("Spawning enabled micro agents...");
        let results = factory.spawn_all_enabled().await;
        let spawned = results.iter().filter(|r| r.is_ok()).count();
        let failed = results.iter().filter(|r| r.is_err()).count();
        tracing::info!(spawned = spawned, failed = failed, "Micro agent spawn complete");
    });

    // Periodic working memory cleanup
    let wm = state.working_memory.clone();
    tokio::spawn(async move {
        let mut interval = tokio::time::interval(std::time::Duration::from_secs(300));
        loop {
            interval.tick().await;
            let mut wm = wm.write().await;
            wm.cleanup_expired();
        }
    });

    // Periodic short-term memory pruning
    let stm = state.short_term_memory.clone();
    tokio::spawn(async move {
        let mut interval = tokio::time::interval(std::time::Duration::from_secs(3600));
        loop {
            interval.tick().await;
            match stm.prune_expired().await {
                Ok(pruned) if pruned > 0 => tracing::info!(pruned = pruned, "Short-term memory pruned"),
                Ok(_) => {},
                Err(e) => tracing::error!(error = %e, "Short-term memory pruning failed"),
            }
        }
    });

    // Periodic long-term memory pruning (low confidence)
    let ltm = state.long_term_memory.clone();
    tokio::spawn(async move {
        let mut interval = tokio::time::interval(std::time::Duration::from_secs(86400));
        loop {
            interval.tick().await;
            match ltm.prune_low_confidence().await {
                Ok(pruned) if pruned > 0 => tracing::info!(pruned = pruned, "Long-term memory pruned"),
                Ok(_) => {},
                Err(e) => tracing::error!(error = %e, "Long-term memory pruning failed"),
            }
        }
    });

    // Build the Axum app
    let app = server::build_app(state, &config);
    let bind_addr = config.bind_addr();

    tracing::info!("🚀 NEXUS Core HTTP server binding to {}", bind_addr);

    let listener = tokio::net::TcpListener::bind(&bind_addr).await?;
    axum::serve(listener, app).await?;

    // Clean up
    ipc_handle.abort();
    tracing::info!("NEXUS Core shut down complete");

    Ok(())
}
