// =============================================================================
// NEXUS Core — Unix Domain Socket Server/Client
// =============================================================================
// Provides IPC communication between NEXUS Core and external services
// via Unix domain sockets with length-prefixed JSON framing.

use std::path::Path;
use tokio::net::UnixListener;
use tokio::sync::broadcast;

use crate::shared::types::NexusMessage;
use crate::ipc::message;

/// IPC socket error type.
#[derive(Debug)]
pub enum SocketError {
    BindError(String),
    AcceptError(String),
    ReadError(String),
    WriteError(String),
}

impl std::fmt::Display for SocketError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            SocketError::BindError(msg) => write!(f, "Socket bind error: {}", msg),
            SocketError::AcceptError(msg) => write!(f, "Socket accept error: {}", msg),
            SocketError::ReadError(msg) => write!(f, "Socket read error: {}", msg),
            SocketError::WriteError(msg) => write!(f, "Socket write error: {}", msg),
        }
    }
}

impl std::error::Error for SocketError {}

/// The IPC socket server listens for connections and routes messages.
pub struct IpcSocketServer {
    socket_path: String,
    tx: broadcast::Sender<NexusMessage>,
}

impl IpcSocketServer {
    /// Create a new IPC socket server.
    pub fn new(socket_path: &str) -> Self {
        let (tx, _) = broadcast::channel(1024);
        Self {
            socket_path: socket_path.to_string(),
            tx,
        }
    }

    /// Get a sender for broadcasting messages.
    pub fn sender(&self) -> broadcast::Sender<NexusMessage> {
        self.tx.clone()
    }

    /// Get a receiver for listening to messages.
    pub fn subscribe(&self) -> broadcast::Receiver<NexusMessage> {
        self.tx.subscribe()
    }

    /// Start the IPC socket server.
    pub async fn start(&self) -> Result<(), SocketError> {
        // Remove existing socket file
        let path = Path::new(&self.socket_path);
        if path.exists() {
            let _ = std::fs::remove_file(path);
        }

        // Ensure parent directory exists
        if let Some(parent) = path.parent() {
            let _ = std::fs::create_dir_all(parent);
        }

        let listener = UnixListener::bind(path)
            .map_err(|e| SocketError::BindError(format!("{}: {}", self.socket_path, e)))?;

        tracing::info!(path = %self.socket_path, "IPC socket server started");

        let tx = self.tx.clone();

        // Accept connections in a loop
        loop {
            match listener.accept().await {
                Ok((stream, _addr)) => {
                    let tx = tx.clone();
                    tokio::spawn(async move {
                        let (mut reader, mut writer) = tokio::io::split(stream);

                        // Read messages from the client
                        loop {
                            match message::read_frame(&mut reader).await {
                                Ok(msg) => {
                                    tracing::debug!(
                                        source = %msg.source,
                                        target = %msg.target,
                                        msg_type = ?msg.msg_type,
                                        "IPC received message"
                                    );

                                    // Broadcast the message
                                    let _ = tx.send(msg.clone());

                                    // Send an acknowledgment
                                    let ack = message::create_response(
                                        &msg,
                                        crate::shared::types::MessageType::Status,
                                        {
                                            let mut p = std::collections::HashMap::new();
                                            p.insert("status".into(), serde_json::json!("received"));
                                            p
                                        },
                                    );

                                    if let Err(e) = message::write_frame(&mut writer, &ack).await {
                                        tracing::error!(error = %e, "Failed to send IPC acknowledgment");
                                        break;
                                    }
                                }
                                Err(message::MessageError::IoError(_)) => {
                                    // Connection closed
                                    break;
                                }
                                Err(e) => {
                                    tracing::error!(error = %e, "IPC message read error");
                                    break;
                                }
                            }
                        }
                    });
                }
                Err(e) => {
                    tracing::error!(error = %e, "Failed to accept IPC connection");
                }
            }
        }
    }

    /// Send a message through the IPC socket (client mode).
    pub async fn send_message(
        socket_path: &str,
        msg: &NexusMessage,
    ) -> Result<NexusMessage, SocketError> {
        let stream = tokio::net::UnixStream::connect(socket_path)
            .await
            .map_err(|e| SocketError::BindError(e.to_string()))?;

        let (mut reader, mut writer) = tokio::io::split(stream);

        // Send the message
        message::write_frame(&mut writer, msg)
            .await
            .map_err(|e| SocketError::WriteError(e.to_string()))?;

        // Read the response
        let response = message::read_frame(&mut reader)
            .await
            .map_err(|e| SocketError::ReadError(e.to_string()))?;

        Ok(response)
    }
}
