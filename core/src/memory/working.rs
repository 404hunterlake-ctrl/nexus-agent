// =============================================================================
// NEXUS Core — Working Memory (Current Session)
// =============================================================================
// In-memory storage for the current session context. Cleared on restart.
// Holds conversation context, active tasks, and temporary data.

use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;
use chrono::Utc;

/// A working memory entry.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct WorkingMemoryEntry {
    pub key: String,
    pub value: serde_json::Value,
    pub created_at: String,
    pub updated_at: String,
    pub expires_at: Option<String>,
}

/// Working memory stores current session context in-memory.
#[derive(Debug)]
pub struct WorkingMemory {
    entries: HashMap<String, WorkingMemoryEntry>,
    /// Maximum number of entries before eviction
    max_entries: usize,
}

impl WorkingMemory {
    /// Create a new working memory.
    pub fn new(max_entries: usize) -> Self {
        Self {
            entries: HashMap::new(),
            max_entries,
        }
    }

    /// Create a shared working memory.
    pub fn shared(max_entries: usize) -> Arc<RwLock<Self>> {
        Arc::new(RwLock::new(Self::new(max_entries)))
    }

    /// Store a value in working memory.
    pub fn set(&mut self, key: &str, value: serde_json::Value) {
        let now = Utc::now().to_rfc3339();
        let entry = WorkingMemoryEntry {
            key: key.to_string(),
            value,
            created_at: now.clone(),
            updated_at: now,
            expires_at: None,
        };

        // Evict oldest entries if at capacity
        if self.entries.len() >= self.max_entries && !self.entries.contains_key(key) {
            if let Some(oldest_key) = self.entries
                .iter()
                .min_by_key(|(_, e)| &e.updated_at)
                .map(|(k, _)| k.clone())
            {
                self.entries.remove(&oldest_key);
                tracing::debug!(evicted_key = %oldest_key, "Evicted oldest working memory entry");
            }
        }

        self.entries.insert(key.to_string(), entry);
    }

    /// Store a value with an expiration time.
    pub fn set_with_expiry(
        &mut self,
        key: &str,
        value: serde_json::Value,
        expires_in_secs: u64,
    ) {
        let now = Utc::now();
        let expires_at = (now + chrono::Duration::seconds(expires_in_secs as i64)).to_rfc3339();

        let entry = WorkingMemoryEntry {
            key: key.to_string(),
            value,
            created_at: now.to_rfc3339(),
            updated_at: now.to_rfc3339(),
            expires_at: Some(expires_at),
        };

        if self.entries.len() >= self.max_entries && !self.entries.contains_key(key) {
            if let Some(oldest_key) = self.entries
                .iter()
                .min_by_key(|(_, e)| &e.updated_at)
                .map(|(k, _)| k.clone())
            {
                self.entries.remove(&oldest_key);
            }
        }

        self.entries.insert(key.to_string(), entry);
    }

    /// Get a value from working memory.
    pub fn get(&mut self, key: &str) -> Option<serde_json::Value> {
        if let Some(entry) = self.entries.get(key) {
            // Check expiration
            if let Some(ref expires_at) = entry.expires_at {
                if let Ok(expiry) = chrono::DateTime::parse_from_rfc3339(expires_at) {
                    if Utc::now() > expiry.with_timezone(&Utc) {
                        self.entries.remove(key);
                        return None;
                    }
                }
            }
            Some(entry.value.clone())
        } else {
            None
        }
    }

    /// Remove a value from working memory.
    pub fn remove(&mut self, key: &str) -> Option<serde_json::Value> {
        self.entries.remove(key).map(|e| e.value)
    }

    /// Check if a key exists (and is not expired).
    pub fn contains(&mut self, key: &str) -> bool {
        self.get(key).is_some()
    }

    /// Clear all working memory entries.
    pub fn clear(&mut self) {
        let count = self.entries.len();
        self.entries.clear();
        tracing::info!(cleared = count, "Working memory cleared");
    }

    /// Get all keys in working memory.
    pub fn keys(&self) -> Vec<String> {
        self.entries.keys().cloned().collect()
    }

    /// Get the number of entries in working memory.
    pub fn len(&self) -> usize {
        self.entries.len()
    }

    /// Check if working memory is empty.
    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }

    /// Clean up expired entries.
    pub fn cleanup_expired(&mut self) -> usize {
        let now = Utc::now();
        let expired_keys: Vec<String> = self.entries
            .iter()
            .filter_map(|(key, entry)| {
                if let Some(ref expires_at) = entry.expires_at {
                    if let Ok(expiry) = chrono::DateTime::parse_from_rfc3339(expires_at) {
                        if now > expiry.with_timezone(&Utc) {
                            return Some(key.clone());
                        }
                    }
                }
                None
            })
            .collect();

        let count = expired_keys.len();
        for key in &expired_keys {
            self.entries.remove(key);
        }

        if count > 0 {
            tracing::debug!(expired = count, "Cleaned up expired working memory entries");
        }
        count
    }

    /// Get a snapshot of all working memory entries.
    pub fn snapshot(&self) -> Vec<WorkingMemoryEntry> {
        self.entries.values().cloned().collect()
    }

    /// Set the active conversation ID.
    pub fn set_active_conversation(&mut self, conversation_id: &str) {
        self.set("active_conversation", serde_json::json!(conversation_id));
    }

    /// Get the active conversation ID.
    pub fn get_active_conversation(&mut self) -> Option<String> {
        self.get("active_conversation")
            .and_then(|v| v.as_str().map(|s| s.to_string()))
    }

    /// Add context for the current session.
    pub fn add_context(&mut self, key: &str, value: &str) {
        let mut context = self.get("session_context")
            .and_then(|v| v.as_object().cloned())
            .unwrap_or_default();
        context.insert(key.to_string(), serde_json::json!(value));
        self.set("session_context", serde_json::json!(context));
    }

    /// Get the full session context.
    pub fn get_context(&mut self) -> serde_json::Value {
        self.get("session_context").unwrap_or(serde_json::json!({}))
    }
}
