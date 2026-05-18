// =============================================================================
// NEXUS Core — Free Tier Window Tracker
// =============================================================================
// Tracks usage per model, calculates reset times, and auto-rotates when
// limits are hit. Each model has a window of N requests that resets after
// a configurable number of hours.

use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;
use chrono::{Utc, DateTime, Duration as ChronoDuration};

use crate::shared::types::{FreeTierStatus, ModelTier};
use crate::model_router::registry::ModelRegistry;

/// Per-model usage window state.
#[derive(Debug, Clone)]
struct WindowState {
    /// Number of requests used in the current period
    used: u32,
    /// Maximum requests allowed in the period
    limit: u32,
    /// When the current window started (RFC 3339)
    window_start: DateTime<Utc>,
    /// How many hours before the window resets
    reset_hours: u32,
    /// The tier type for this model
    tier: ModelTier,
}

impl WindowState {
    /// Calculate the reset time for this window.
    fn resets_at(&self) -> DateTime<Utc> {
        self.window_start + ChronoDuration::hours(self.reset_hours as i64)
    }

    /// Check if the window has expired and should be reset.
    fn is_expired(&self) -> bool {
        Utc::now() >= self.resets_at()
    }

    /// Check if a new request can be made.
    fn is_available(&self) -> bool {
        if self.is_expired() {
            return true; // Window expired, available after reset
        }
        self.used < self.limit
    }

    /// Convert to FreeTierStatus for API responses.
    fn to_status(&self, model_id: &str) -> FreeTierStatus {
        let expired = self.is_expired();
        FreeTierStatus {
            model_id: model_id.to_string(),
            tier: self.tier.clone(),
            used_this_period: if expired { 0 } else { self.used },
            limit_this_period: self.limit,
            resets_at: self.resets_at().to_rfc3339(),
            is_available: self.is_available(),
        }
    }
}

/// Window tracker manages per-model usage windows for free tier rotation.
#[derive(Debug)]
pub struct WindowTracker {
    windows: HashMap<String, WindowState>,
}

impl WindowTracker {
    /// Create a new window tracker.
    pub fn new() -> Self {
        Self {
            windows: HashMap::new(),
        }
    }

    /// Create a shared (Arc<RwLock<>>) window tracker.
    pub fn shared() -> Arc<RwLock<Self>> {
        Arc::new(RwLock::new(Self::new()))
    }

    /// Initialize windows from the model registry.
    pub fn init_from_registry(&mut self, registry: &ModelRegistry) {
        for model in registry.list_all() {
            self.windows.insert(model.model_id.clone(), WindowState {
                used: 0,
                limit: model.window_size,
                window_start: Utc::now(),
                reset_hours: model.window_reset_hours,
                tier: model.tier.clone(),
            });
        }
        tracing::info!("Initialized {} model windows", self.windows.len());
    }

    /// Check if a model is available (window not exhausted).
    /// Automatically resets expired windows.
    pub fn is_available(&mut self, model_id: &str) -> bool {
        if let Some(state) = self.windows.get_mut(model_id) {
            if state.is_expired() {
                // Auto-reset expired window
                state.used = 0;
                state.window_start = Utc::now();
                tracing::info!(model_id = model_id, "Window reset for model");
            }
            state.is_available()
        } else {
            // Unknown model — assume available (will be registered on first use)
            true
        }
    }

    /// Record a usage event for a model. Returns false if limit was hit.
    pub fn record_usage(&mut self, model_id: &str) -> bool {
        if let Some(state) = self.windows.get_mut(model_id) {
            if state.is_expired() {
                state.used = 0;
                state.window_start = Utc::now();
            }
            if state.used >= state.limit {
                tracing::warn!(model_id = model_id, used = state.used, limit = state.limit, "Window limit hit");
                return false;
            }
            state.used += 1;
            tracing::debug!(model_id = model_id, used = state.used, limit = state.limit, "Recorded usage");
            true
        } else {
            tracing::debug!(model_id = model_id, "Unknown model, assuming available");
            true
        }
    }

    /// Register a new model window.
    pub fn register_window(
        &mut self,
        model_id: &str,
        tier: ModelTier,
        limit: u32,
        reset_hours: u32,
    ) {
        self.windows.insert(model_id.to_string(), WindowState {
            used: 0,
            limit,
            window_start: Utc::now(),
            reset_hours,
            tier,
        });
        tracing::info!(model_id = model_id, limit = limit, reset_hours = reset_hours, "Registered model window");
    }

    /// Get the status of a model's free tier window.
    pub fn get_status(&mut self, model_id: &str) -> Option<FreeTierStatus> {
        if let Some(state) = self.windows.get_mut(model_id) {
            if state.is_expired() {
                state.used = 0;
                state.window_start = Utc::now();
            }
            Some(state.to_status(model_id))
        } else {
            None
        }
    }

    /// Get status for all tracked models.
    pub fn get_all_status(&mut self) -> Vec<FreeTierStatus> {
        let model_ids: Vec<String> = self.windows.keys().cloned().collect();
        let mut statuses = Vec::new();
        for model_id in model_ids {
            if let Some(status) = self.get_status(&model_id) {
                statuses.push(status);
            }
        }
        statuses
    }

    /// Find the next model that has an available window from a list of candidates.
    /// Returns the model_id of the first available model.
    pub fn find_available(&mut self, candidate_model_ids: &[String]) -> Option<String> {
        for model_id in candidate_model_ids {
            if self.is_available(model_id) {
                return Some(model_id.clone());
            }
        }
        None
    }

    /// Get the time until a specific model's window resets.
    pub fn time_until_reset(&self, model_id: &str) -> Option<chrono::Duration> {
        self.windows.get(model_id).map(|state| {
            let resets_at = state.resets_at();
            let now = Utc::now();
            if resets_at > now {
                resets_at - now
            } else {
                chrono::Duration::zero()
            }
        })
    }

    /// Reset a specific model's window manually.
    pub fn reset_window(&mut self, model_id: &str) {
        if let Some(state) = self.windows.get_mut(model_id) {
            state.used = 0;
            state.window_start = Utc::now();
            tracing::info!(model_id = model_id, "Manually reset model window");
        }
    }

    /// Reset all windows.
    pub fn reset_all(&mut self) {
        for state in self.windows.values_mut() {
            state.used = 0;
            state.window_start = Utc::now();
        }
        tracing::info!("Reset all model windows");
    }
}
