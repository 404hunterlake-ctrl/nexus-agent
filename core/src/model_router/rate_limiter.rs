// =============================================================================
// NEXUS Core — Per-Model Rate Limiter
// =============================================================================
// Token bucket rate limiter for each model. Enforces per-minute and per-day
// rate limits to prevent API abuse and stay within free tier boundaries.

use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;
use chrono::{Utc, DateTime, Duration as ChronoDuration};

/// Token bucket state for a single model.
#[derive(Debug, Clone)]
struct BucketState {
    /// Remaining tokens in the current minute window
    minute_remaining: u32,
    /// Maximum tokens per minute
    minute_limit: u32,
    /// When the current minute window started
    minute_window_start: DateTime<Utc>,

    /// Remaining tokens in the current day window
    day_remaining: u32,
    /// Maximum tokens per day
    day_limit: u32,
    /// When the current day window started
    day_window_start: DateTime<Utc>,
}

impl BucketState {
    fn new(per_min: u32, per_day: u32) -> Self {
        let now = Utc::now();
        Self {
            minute_remaining: per_min,
            minute_limit: per_min,
            minute_window_start: now,
            day_remaining: per_day,
            day_limit: per_day,
            day_window_start: now,
        }
    }

    /// Check and refill windows as needed.
    fn refill(&mut self) {
        let now = Utc::now();

        // Refill minute window
        if now >= self.minute_window_start + ChronoDuration::minutes(1) {
            self.minute_remaining = self.minute_limit;
            self.minute_window_start = now;
        }

        // Refill day window
        if now >= self.day_window_start + ChronoDuration::hours(24) {
            self.day_remaining = self.day_limit;
            self.day_window_start = now;
        }
    }

    /// Try to consume one request. Returns true if allowed.
    fn try_consume(&mut self) -> bool {
        self.refill();
        if self.minute_remaining > 0 && self.day_remaining > 0 {
            self.minute_remaining -= 1;
            self.day_remaining -= 1;
            true
        } else {
            false
        }
    }

    /// Check if a request would be allowed without consuming.
    fn check(&mut self) -> bool {
        self.refill();
        self.minute_remaining > 0 && self.day_remaining > 0
    }
}

/// Rate limiter for all models.
#[derive(Debug)]
pub struct RateLimiter {
    buckets: HashMap<String, BucketState>,
}

impl RateLimiter {
    /// Create a new rate limiter.
    pub fn new() -> Self {
        Self {
            buckets: HashMap::new(),
        }
    }

    /// Create a shared (Arc<RwLock<>>) rate limiter.
    pub fn shared() -> Arc<RwLock<Self>> {
        Arc::new(RwLock::new(Self::new()))
    }

    /// Register rate limits for a model.
    pub fn register(&mut self, model_id: &str, per_min: u32, per_day: u32) {
        self.buckets.insert(model_id.to_string(), BucketState::new(per_min, per_day));
        tracing::debug!(model_id = model_id, per_min = per_min, per_day = per_day, "Registered rate limits");
    }

    /// Try to make a request for a model. Returns true if allowed.
    pub fn try_request(&mut self, model_id: &str) -> bool {
        if let Some(bucket) = self.buckets.get_mut(model_id) {
            let allowed = bucket.try_consume();
            if !allowed {
                tracing::warn!(model_id = model_id, "Rate limit exceeded for model");
            }
            allowed
        } else {
            // Unknown model — allow by default, but warn
            tracing::debug!(model_id = model_id, "No rate limit configured, allowing request");
            true
        }
    }

    /// Check if a request would be allowed without consuming a token.
    pub fn check(&mut self, model_id: &str) -> bool {
        if let Some(bucket) = self.buckets.get_mut(model_id) {
            bucket.check()
        } else {
            true
        }
    }

    /// Get remaining requests for a model in the current minute.
    pub fn remaining_minute(&mut self, model_id: &str) -> u32 {
        if let Some(bucket) = self.buckets.get_mut(model_id) {
            bucket.refill();
            bucket.minute_remaining
        } else {
            u32::MAX
        }
    }

    /// Get remaining requests for a model in the current day.
    pub fn remaining_day(&mut self, model_id: &str) -> u32 {
        if let Some(bucket) = self.buckets.get_mut(model_id) {
            bucket.refill();
            bucket.day_remaining
        } else {
            u32::MAX
        }
    }

    /// Remove rate limits for a model.
    pub fn unregister(&mut self, model_id: &str) {
        self.buckets.remove(model_id);
    }

    /// Reset all rate limits.
    pub fn reset_all(&mut self) {
        for bucket in self.buckets.values_mut() {
            bucket.minute_remaining = bucket.minute_limit;
            bucket.day_remaining = bucket.day_limit;
            bucket.minute_window_start = Utc::now();
            bucket.day_window_start = Utc::now();
        }
        tracing::info!("Reset all rate limiters");
    }

    /// List all models with their current rate limit status.
    pub fn list_status(&mut self) -> Vec<RateLimitStatus> {
        let mut statuses = Vec::new();
        for (model_id, bucket) in self.buckets.iter_mut() {
            bucket.refill();
            statuses.push(RateLimitStatus {
                model_id: model_id.clone(),
                minute_remaining: bucket.minute_remaining,
                minute_limit: bucket.minute_limit,
                day_remaining: bucket.day_remaining,
                day_limit: bucket.day_limit,
            });
        }
        statuses
    }
}

/// Rate limit status for a model.
#[derive(Debug, Clone, serde::Serialize)]
pub struct RateLimitStatus {
    pub model_id: String,
    pub minute_remaining: u32,
    pub minute_limit: u32,
    pub day_remaining: u32,
    pub day_limit: u32,
}
