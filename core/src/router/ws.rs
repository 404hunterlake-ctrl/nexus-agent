// =============================================================================
// NEXUS Core — WebSocket Handler
// =============================================================================
// Handles WebSocket connections for real-time communication with the frontend.

use axum::{
    extract::{State, WebSocketUpgrade, ws::{Message, WebSocket}},
    response::IntoResponse,
};
use futures::{SinkExt, StreamExt};
use std::sync::Arc;
use tokio::sync::{broadcast, RwLock};

use crate::shared::types::NexusMessage;
use crate::ipc::message;

/// Shared WebSocket state.
#[derive(Debug, Clone)]
pub struct WsState {
    pub broadcast_tx: broadcast::Sender<WsBroadcastMessage>,
}

/// Messages broadcast to all connected WebSocket clients.
#[derive(Debug, Clone, serde::Serialize)]
pub struct WsBroadcastMessage {
    pub msg_type: String,
    pub payload: serde_json::Value,
    pub timestamp: String,
}

impl WsState {
    pub fn new() -> Self {
        let (broadcast_tx, _) = broadcast::channel(1024);
        Self { broadcast_tx }
    }

    /// Broadcast a message to all connected clients.
    pub fn broadcast(&self, msg_type: &str, payload: serde_json::Value) {
        let msg = WsBroadcastMessage {
            msg_type: msg_type.to_string(),
            payload,
            timestamp: chrono::Utc::now().to_rfc3339(),
        };
        let _ = self.broadcast_tx.send(msg);
    }

    /// Broadcast an incoming NexusMessage from a WebSocket client to all other clients.
    /// This routes the message so other parts of the system can handle it.
    pub fn broadcast_incoming(&self, msg: &NexusMessage) {
        let payload = serde_json::to_value(msg).unwrap_or(serde_json::json!({}));
        self.broadcast(&format!("ws_incoming_{}", msg.msg_type.to_string().to_lowercase()), payload);
    }
}

/// Handle a WebSocket upgrade request.
pub async fn ws_handler(
    ws: WebSocketUpgrade,
    State(state): State<crate::router::api::AppState>,
) -> impl IntoResponse {
    ws.on_upgrade(move |socket| handle_socket(socket, state.ws_state))
}

/// Handle an individual WebSocket connection.
async fn handle_socket(socket: WebSocket, state: WsState) {
    let (mut sender, mut receiver) = socket.split();
    let mut rx = state.broadcast_tx.subscribe();

    tracing::info!("New WebSocket connection established");

    // Spawn a task to send broadcast messages to this client
    let send_task = tokio::spawn(async move {
        while let Ok(msg) = rx.recv().await {
            let json = match serde_json::to_string(&msg) {
                Ok(j) => j,
                Err(e) => {
                    tracing::error!(error = %e, "Failed to serialize broadcast message");
                    continue;
                }
            };

            if sender.send(Message::Text(json)).await.is_err() {
                break;
            }
        }
    });

    // Handle incoming messages from the client
    let recv_state = state.clone();
    let recv_task = tokio::spawn(async move {
        while let Some(msg) = receiver.next().await {
            match msg {
                Ok(Message::Text(text)) => {
                    // Try to parse as a NexusMessage
                    match serde_json::from_str::<NexusMessage>(&text) {
                        Ok(nexus_msg) => {
                            tracing::debug!(
                                source = %nexus_msg.source,
                                target = %nexus_msg.target,
                                msg_type = ?nexus_msg.msg_type,
                                "Received WebSocket message"
                            );
                            // Broadcast the incoming message to other parts of the system
                            recv_state.broadcast_incoming(&nexus_msg);
                        }
                        Err(e) => {
                            tracing::warn!(error = %e, "Failed to parse WebSocket message as NexusMessage");
                        }
                    }
                }
                Ok(Message::Close(_)) => {
                    tracing::info!("WebSocket connection closed by client");
                    break;
                }
                Ok(Message::Ping(data)) => {
                    // Ping is handled automatically by axum
                    let _ = data;
                }
                Ok(Message::Pong(_)) => {
                    // Pong is handled automatically
                }
                Ok(Message::Binary(data)) => {
                    // Try to decode as a framed NexusMessage
                    match message::decode_message(&data) {
                        Ok(nexus_msg) => {
                            tracing::debug!(
                                source = %nexus_msg.source,
                                "Received binary WebSocket message"
                            );
                            // Broadcast the incoming binary message to other parts of the system
                            recv_state.broadcast_incoming(&nexus_msg);
                        }
                        Err(e) => {
                            tracing::warn!(error = %e, "Failed to decode binary WebSocket message");
                        }
                    }
                }
                Err(e) => {
                    tracing::error!(error = %e, "WebSocket receive error");
                    break;
                }
            }
        }
    });

    // Wait for either task to finish
    tokio::select! {
        _ = send_task => {},
        _ = recv_task => {},
    }

    tracing::info!("WebSocket connection ended");
}
