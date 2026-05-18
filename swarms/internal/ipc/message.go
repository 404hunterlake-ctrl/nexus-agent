// Package ipc implements the NEXUS inter-process communication protocol.
// This file provides message framing with 4-byte big-endian length prefix
// and JSON payload, as specified in the NEXUS protocol specification §2.
package ipc

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"

	nexus "github.com/404hunterlake-ctrl/nexus-agent/shared"
)

// MaxPayloadSize is the maximum allowed payload size (16 MiB per protocol spec).
const MaxPayloadSize = 16 * 1024 * 1024

// EncodeMessage serializes a NexusMessage into a length-prefixed frame:
//
//	[4 bytes: big-endian u32 length][JSON payload]
func EncodeMessage(msg *nexus.NexusMessage) ([]byte, error) {
	if msg == nil {
		return nil, fmt.Errorf("cannot encode nil message")
	}
	payload, err := json.Marshal(msg)
	if err != nil {
		return nil, fmt.Errorf("json marshal: %w", err)
	}
	if len(payload) > MaxPayloadSize {
		return nil, fmt.Errorf("payload size %d exceeds maximum %d bytes", len(payload), MaxPayloadSize)
	}

	frame := make([]byte, 4+len(payload))
	binary.BigEndian.PutUint32(frame[:4], uint32(len(payload)))
	copy(frame[4:], payload)
	return frame, nil
}

// DecodeMessage reads a length-prefixed frame from the reader and
// deserializes it into a NexusMessage.
func DecodeMessage(r io.Reader) (*nexus.NexusMessage, error) {
	// Read the 4-byte length prefix.
	var lengthBuf [4]byte
	if _, err := io.ReadFull(r, lengthBuf[:]); err != nil {
		return nil, fmt.Errorf("read length prefix: %w", err)
	}
	length := binary.BigEndian.Uint32(lengthBuf[:])

	if length == 0 {
		return nil, fmt.Errorf("empty payload (length=0)")
	}
	if length > MaxPayloadSize {
		return nil, fmt.Errorf("payload size %d exceeds maximum %d bytes", length, MaxPayloadSize)
	}

	// Read the JSON payload.
	payload := make([]byte, length)
	if _, err := io.ReadFull(r, payload); err != nil {
		return nil, fmt.Errorf("read payload (%d bytes): %w", length, err)
	}

	var msg nexus.NexusMessage
	if err := json.Unmarshal(payload, &msg); err != nil {
		return nil, fmt.Errorf("json unmarshal: %w", err)
	}
	return &msg, nil
}

// EncodePayload marshals an arbitrary value to JSON bytes for use in
// NexusMessage.Payload. This is a convenience function since Payload
// is map[string]interface{}.
func EncodePayload(v interface{}) (map[string]interface{}, error) {
	if v == nil {
		return map[string]interface{}{}, nil
	}

	// Round-trip through JSON to convert any struct into map[string]interface{}.
	raw, err := json.Marshal(v)
	if err != nil {
		return nil, fmt.Errorf("marshal payload: %w", err)
	}
	var result map[string]interface{}
	if err := json.Unmarshal(raw, &result); err != nil {
		return nil, fmt.Errorf("unmarshal payload: %w", err)
	}
	return result, nil
}

// DecodePayload extracts a value from a map[string]interface{} payload
// into a typed struct. This is a convenience function for message consumers.
func DecodePayload(payload map[string]interface{}, target interface{}) error {
	raw, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("re-marshal payload: %w", err)
	}
	if err := json.Unmarshal(raw, target); err != nil {
		return fmt.Errorf("unmarshal into target: %w", err)
	}
	return nil
}
