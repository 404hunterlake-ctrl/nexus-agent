package swarm

import (
	"encoding/json"
	"fmt"
)

// ipcEncodePayload marshals a Go value into map[string]interface{} via JSON round-trip.
func ipcEncodePayload(v interface{}) (map[string]interface{}, error) {
	if v == nil {
		return map[string]interface{}{}, nil
	}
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

// ipcDecodePayload unmarshals a map[string]interface{} into a typed struct via JSON round-trip.
func ipcDecodePayload(payload map[string]interface{}, target interface{}) error {
	raw, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("re-marshal payload: %w", err)
	}
	if err := json.Unmarshal(raw, target); err != nil {
		return fmt.Errorf("unmarshal into target: %w", err)
	}
	return nil
}
