// =============================================================================
// NEXUS Core — IPC Message Framing
// =============================================================================
// Implements 4-byte length prefix framing for IPC messages.
// Messages are encoded as: [4-byte big-endian length][JSON payload]

use std::io;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::tcp::OwnedReadHalf;

use crate::shared::types::NexusMessage;

/// IPC message encoding/decoding error.
#[derive(Debug)]
pub enum MessageError {
    IoError(io::Error),
    SerializationError(String),
    DeserializationError(String),
    FrameTooLarge(usize),
    InvalidFrame,
}

impl std::fmt::Display for MessageError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            MessageError::IoError(e) => write!(f, "IO error: {}", e),
            MessageError::SerializationError(msg) => write!(f, "Serialization error: {}", msg),
            MessageError::DeserializationError(msg) => write!(f, "Deserialization error: {}", msg),
            MessageError::FrameTooLarge(size) => write!(f, "Frame too large: {} bytes", size),
            MessageError::InvalidFrame => write!(f, "Invalid frame format"),
        }
    }
}

impl std::error::Error for MessageError {}

impl From<io::Error> for MessageError {
    fn from(err: io::Error) -> Self {
        MessageError::IoError(err)
    }
}

/// Maximum frame size (10 MB).
const MAX_FRAME_SIZE: usize = 10 * 1024 * 1024;

/// Encode a NexusMessage into a framed binary format.
/// Format: [4-byte big-endian length][JSON payload]
pub fn encode_message(msg: &NexusMessage) -> Result<Vec<u8>, MessageError> {
    let json = serde_json::to_vec(msg)
        .map_err(|e| MessageError::SerializationError(e.to_string()))?;

    if json.len() > MAX_FRAME_SIZE {
        return Err(MessageError::FrameTooLarge(json.len()));
    }

    let mut frame = Vec::with_capacity(4 + json.len());
    let len = (json.len() as u32).to_be_bytes();
    frame.extend_from_slice(&len);
    frame.extend_from_slice(&json);

    Ok(frame)
}

/// Decode a framed binary message into a NexusMessage.
pub fn decode_message(data: &[u8]) -> Result<NexusMessage, MessageError> {
    if data.len() < 4 {
        return Err(MessageError::InvalidFrame);
    }

    let len_bytes: [u8; 4] = data[..4].try_into().map_err(|_| MessageError::InvalidFrame)?;
    let len = u32::from_be_bytes(len_bytes) as usize;

    if len > MAX_FRAME_SIZE {
        return Err(MessageError::FrameTooLarge(len));
    }

    if data.len() < 4 + len {
        return Err(MessageError::InvalidFrame);
    }

    let json = &data[4..4 + len];
    serde_json::from_slice(json)
        .map_err(|e| MessageError::DeserializationError(e.to_string()))
}

/// Read a framed message from an async stream.
pub async fn read_frame<R: AsyncReadExt + Unpin>(
    reader: &mut R,
) -> Result<NexusMessage, MessageError> {
    // Read the 4-byte length prefix
    let mut len_buf = [0u8; 4];
    reader.read_exact(&mut len_buf).await?;
    let len = u32::from_be_bytes(len_buf) as usize;

    if len > MAX_FRAME_SIZE {
        return Err(MessageError::FrameTooLarge(len));
    }

    // Read the JSON payload
    let mut payload = vec![0u8; len];
    reader.read_exact(&mut payload).await?;

    serde_json::from_slice(&payload)
        .map_err(|e| MessageError::DeserializationError(e.to_string()))
}

/// Write a framed message to an async stream.
pub async fn write_frame<W: AsyncWriteExt + Unpin>(
    writer: &mut W,
    msg: &NexusMessage,
) -> Result<(), MessageError> {
    let frame = encode_message(msg)?;
    writer.write_all(&frame).await?;
    writer.flush().await?;
    Ok(())
}

/// Create a new NexusMessage with auto-generated fields.
pub fn create_message(
    source: &str,
    target: &str,
    msg_type: crate::shared::types::MessageType,
    payload: std::collections::HashMap<String, serde_json::Value>,
) -> NexusMessage {
    NexusMessage {
        id: uuid::Uuid::new_v4().to_string(),
        source: source.to_string(),
        target: target.to_string(),
        msg_type,
        payload,
        timestamp: chrono::Utc::now().timestamp_millis(),
        correlation_id: uuid::Uuid::new_v4().to_string(),
    }
}

/// Create a response message that correlates to a request.
pub fn create_response(
    request: &NexusMessage,
    msg_type: crate::shared::types::MessageType,
    payload: std::collections::HashMap<String, serde_json::Value>,
) -> NexusMessage {
    NexusMessage {
        id: uuid::Uuid::new_v4().to_string(),
        source: request.target.clone(),
        target: request.source.clone(),
        msg_type,
        payload,
        timestamp: chrono::Utc::now().timestamp_millis(),
        correlation_id: request.correlation_id.clone(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::shared::types::MessageType;
    use std::collections::HashMap;

    #[test]
    fn test_encode_decode_roundtrip() {
        let msg = NexusMessage {
            id: "test-id".into(),
            source: "core".into(),
            target: "agent-1".into(),
            msg_type: MessageType::Task,
            payload: {
                let mut p = HashMap::new();
                p.insert("key".into(), serde_json::json!("value"));
                p
            },
            timestamp: 1234567890,
            correlation_id: "corr-123".into(),
        };

        let encoded = encode_message(&msg).unwrap();
        let decoded = decode_message(&encoded).unwrap();

        assert_eq!(decoded.id, "test-id");
        assert_eq!(decoded.source, "core");
        assert_eq!(decoded.target, "agent-1");
        assert_eq!(decoded.msg_type, MessageType::Task);
    }

    #[test]
    fn test_invalid_frame_too_short() {
        let result = decode_message(&[0, 0, 0]);
        assert!(result.is_err());
    }

    #[test]
    fn test_invalid_frame_payload_missing() {
        let mut data = vec![0, 0, 0, 10]; // Claims 10 bytes of payload
        data.push(b'{'); // But only provides 1 byte
        let result = decode_message(&data);
        assert!(result.is_err());
    }

    #[test]
    fn test_create_message() {
        let msg = create_message(
            "core",
            "agent",
            MessageType::Command,
            HashMap::new(),
        );
        assert_eq!(msg.source, "core");
        assert_eq!(msg.target, "agent");
        assert_eq!(msg.msg_type, MessageType::Command);
        assert!(!msg.id.is_empty());
        assert!(!msg.correlation_id.is_empty());
    }

    #[test]
    fn test_create_response() {
        let request = NexusMessage {
            id: "req-1".into(),
            source: "agent".into(),
            target: "core".into(),
            msg_type: MessageType::Task,
            payload: HashMap::new(),
            timestamp: 1000,
            correlation_id: "corr-1".into(),
        };

        let response = create_response(&request, MessageType::Result, HashMap::new());
        assert_eq!(response.source, "core");
        assert_eq!(response.target, "agent");
        assert_eq!(response.correlation_id, "corr-1");
        assert_eq!(response.msg_type, MessageType::Result);
    }
}
