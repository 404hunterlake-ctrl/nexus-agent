// =============================================================================
// NEXUS Core — Smart Model Router
// =============================================================================
// Routes tasks to the best available model based on task type, model strengths,
// availability, rate limits, and free tier windows.
// Implements fallback chains and smart queuing.

use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;

use crate::shared::types::{TaskType, ModelStrength};
use crate::model_router::registry::ModelRegistry;
use crate::model_router::window_tracker::WindowTracker;
use crate::model_router::rate_limiter::RateLimiter;

/// Router decision result.
#[derive(Debug, Clone, serde::Serialize)]
pub struct RoutingDecision {
    /// The selected model ID
    pub model_id: String,
    /// Why this model was chosen
    pub reason: String,
    /// Whether this is the primary choice or a fallback
    pub is_fallback: bool,
    /// Alternative models that were considered
    pub alternatives: Vec<String>,
    /// If the request was queued instead of routed
    pub queued: bool,
    /// Estimated wait time in seconds if queued
    pub estimated_wait_secs: Option<u64>,
}

/// Build the default task→strength mapping.
fn task_strength_mapping() -> HashMap<TaskType, Vec<ModelStrength>> {
    let mut map = HashMap::new();
    map.insert(TaskType::Code, vec![ModelStrength::Code, ModelStrength::Reasoning]);
    map.insert(TaskType::Research, vec![ModelStrength::General, ModelStrength::Reasoning]);
    map.insert(TaskType::Analysis, vec![ModelStrength::Analysis, ModelStrength::Reasoning]);
    map.insert(TaskType::Creative, vec![ModelStrength::Creative, ModelStrength::General]);
    map.insert(TaskType::Scraping, vec![ModelStrength::Fast, ModelStrength::General]);
    map.insert(TaskType::Monitoring, vec![ModelStrength::Fast, ModelStrength::General]);
    map.insert(TaskType::ToolCreation, vec![ModelStrength::Code, ModelStrength::Reasoning]);
    map.insert(TaskType::SkillCreation, vec![ModelStrength::Code, ModelStrength::Creative]);
    map.insert(TaskType::General, vec![ModelStrength::General, ModelStrength::Fast]);
    map
}

/// Build the default fallback chains per task type.
fn fallback_chains() -> HashMap<TaskType, Vec<String>> {
    let mut map = HashMap::new();
    map.insert(TaskType::Code, vec![
        "deepseek-api".into(), "deepseek-web".into(), "groq-api".into(),
        "gpt4-web".into(), "glm4-api".into(), "qwen-api".into(),
        "openrouter-api".into(), "together-api".into(),
    ]);
    map.insert(TaskType::Research, vec![
        "perplexity-api".into(), "gemini-web".into(), "glm4-api".into(),
        "google-ai-studio".into(), "claude-web".into(), "openrouter-api".into(),
    ]);
    map.insert(TaskType::Analysis, vec![
        "glm4-api".into(), "google-ai-studio".into(), "gemini-web".into(),
        "claude-web".into(), "gpt4-web".into(), "deepseek-api".into(),
    ]);
    map.insert(TaskType::Creative, vec![
        "claude-web".into(), "gemini-web".into(), "gpt4-web".into(),
        "mistral-web".into(), "google-ai-studio".into(), "openrouter-api".into(),
    ]);
    map.insert(TaskType::Scraping, vec![
        "groq-api".into(), "qwen-api".into(), "cloudflare-workers-ai".into(),
        "deepseek-api".into(), "nvidia-nim".into(), "together-api".into(),
    ]);
    map.insert(TaskType::Monitoring, vec![
        "groq-api".into(), "qwen-api".into(), "cloudflare-workers-ai".into(),
        "nvidia-nim".into(), "together-api".into(), "huggingface-api".into(),
    ]);
    map.insert(TaskType::ToolCreation, vec![
        "deepseek-api".into(), "groq-api".into(), "glm4-api".into(),
        "gpt4-web".into(), "qwen-api".into(), "openrouter-api".into(),
    ]);
    map.insert(TaskType::SkillCreation, vec![
        "deepseek-api".into(), "claude-web".into(), "glm4-api".into(),
        "gpt4-web".into(), "google-ai-studio".into(), "openrouter-api".into(),
    ]);
    map.insert(TaskType::General, vec![
        "groq-api".into(), "qwen-api".into(), "gemini-web".into(),
        "gpt4-web".into(), "glm4-api".into(), "cloudflare-workers-ai".into(),
        "openrouter-api".into(), "together-api".into(),
    ]);
    map
}

/// The smart model router selects the best available model for a task.
pub struct ModelRouter {
    /// Task type to model strength mapping
    task_strengths: HashMap<TaskType, Vec<ModelStrength>>,
    /// Fallback chains per task type
    fallback_chains: HashMap<TaskType, Vec<String>>,
    /// Reference to the model registry
    registry: Arc<RwLock<ModelRegistry>>,
    /// Reference to the window tracker
    window_tracker: Arc<RwLock<WindowTracker>>,
    /// Reference to the rate limiter
    rate_limiter: Arc<RwLock<RateLimiter>>,
}

impl std::fmt::Debug for ModelRouter {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("ModelRouter")
            .field("task_strengths", &self.task_strengths)
            .field("fallback_chains", &self.fallback_chains)
            .finish()
    }
}

impl ModelRouter {
    /// Create a new model router.
    pub fn new(
        registry: Arc<RwLock<ModelRegistry>>,
        window_tracker: Arc<RwLock<WindowTracker>>,
        rate_limiter: Arc<RwLock<RateLimiter>>,
    ) -> Self {
        Self {
            task_strengths: task_strength_mapping(),
            fallback_chains: fallback_chains(),
            registry,
            window_tracker,
            rate_limiter,
        }
    }

    /// Route a task to the best available model.
    pub async fn route(&self, task_type: &TaskType, preferred_model: Option<&str>) -> RoutingDecision {
        // If a preferred model is specified and available, use it
        if let Some(pref) = preferred_model {
            if self.is_model_available(pref).await {
                return RoutingDecision {
                    model_id: pref.to_string(),
                    reason: "User-specified preferred model".into(),
                    is_fallback: false,
                    alternatives: vec![],
                    queued: false,
                    estimated_wait_secs: None,
                };
            }
            tracing::warn!(model = pref, "Preferred model not available, falling back");
        }

        // Try the fallback chain for this task type
        let chain = self.fallback_chains.get(task_type)
            .cloned()
            .unwrap_or_default();

        if chain.is_empty() {
            // No fallback chain — try any available model
            return self.find_any_available(task_type).await;
        }

        // Find first available model in the fallback chain
        {
            let mut tracker = self.window_tracker.write().await;
            if let Some(model_id) = tracker.find_available(&chain) {
                drop(tracker); // Release lock before checking rate limiter
                let mut limiter = self.rate_limiter.write().await;
                if limiter.try_request(&model_id) {
                    return RoutingDecision {
                        model_id: model_id.clone(),
                        reason: format!("Selected from fallback chain for {:?}", task_type),
                        is_fallback: false,
                        alternatives: chain.iter().filter(|m| **m != model_id).cloned().collect(),
                        queued: false,
                        estimated_wait_secs: None,
                    };
                }
            }
        }

        // All models in chain exhausted — try to find next available with wait estimate
        self.handle_all_exhausted(task_type, &chain).await
    }

    /// Route with queuing — if no model available, queue the request.
    pub async fn route_or_queue(&self, task_type: &TaskType, preferred_model: Option<&str>) -> RoutingDecision {
        let decision = self.route(task_type, preferred_model).await;
        if !decision.queued && !decision.model_id.is_empty() {
            decision
        } else {
            // Calculate minimum wait time across all models in the fallback chain
            let chain = self.fallback_chains.get(task_type)
                .cloned()
                .unwrap_or_default();
            let tracker = self.window_tracker.read().await;
            let min_wait = chain.iter()
                .filter_map(|m| tracker.time_until_reset(m))
                .min()
                .map(|d| d.num_seconds() as u64)
                .unwrap_or(3600);
            drop(tracker);

            RoutingDecision {
                model_id: String::new(),
                reason: "All models exhausted, request queued".into(),
                is_fallback: true,
                alternatives: chain,
                queued: true,
                estimated_wait_secs: Some(min_wait),
            }
        }
    }

    /// Check if a specific model is available for use.
    async fn is_model_available(&self, model_id: &str) -> bool {
        let registry = self.registry.read().await;
        let model_available = registry.get(model_id).map(|m| m.available).unwrap_or(false);
        drop(registry);

        if !model_available {
            return false;
        }

        let mut tracker = self.window_tracker.write().await;
        let window_available = tracker.is_available(model_id);
        drop(tracker);

        if !window_available {
            return false;
        }

        let mut limiter = self.rate_limiter.write().await;
        limiter.check(model_id)
    }

    /// Find any available model matching the task's required strengths.
    async fn find_any_available(&self, task_type: &TaskType) -> RoutingDecision {
        let strengths = self.task_strengths.get(task_type)
            .cloned()
            .unwrap_or_else(|| vec![ModelStrength::General]);

        let registry = self.registry.read().await;
        let candidates: Vec<String> = registry.list_available()
            .iter()
            .filter(|m| m.strength.iter().any(|s| strengths.contains(s)))
            .map(|m| m.model_id.clone())
            .collect();
        drop(registry);

        let mut tracker = self.window_tracker.write().await;
        if let Some(model_id) = tracker.find_available(&candidates) {
            drop(tracker);
            let mut limiter = self.rate_limiter.write().await;
            if limiter.try_request(&model_id) {
                return RoutingDecision {
                    model_id: model_id.clone(),
                    reason: format!("Found available model matching {:?} strengths", strengths),
                    is_fallback: true,
                    alternatives: candidates.into_iter().filter(|m| m != &model_id).collect(),
                    queued: false,
                    estimated_wait_secs: None,
                };
            }
        }

        RoutingDecision {
            model_id: String::new(),
            reason: "No available model found for task".into(),
            is_fallback: true,
            alternatives: candidates,
            queued: false,
            estimated_wait_secs: None,
        }
    }

    /// Handle the case where all models in the chain are exhausted.
    async fn handle_all_exhausted(&self, task_type: &TaskType, chain: &[String]) -> RoutingDecision {
        // Try any available model with matching strengths
        let fallback = self.find_any_available(task_type).await;
        if !fallback.model_id.is_empty() {
            return fallback;
        }

        // Everything is exhausted
        let tracker = self.window_tracker.read().await;
        let min_wait = chain.iter()
            .filter_map(|m| tracker.time_until_reset(m))
            .min()
            .map(|d| d.num_seconds() as u64)
            .unwrap_or(3600);
        drop(tracker);

        RoutingDecision {
            model_id: String::new(),
            reason: format!("All models exhausted for {:?}", task_type),
            is_fallback: true,
            alternatives: chain.to_vec(),
            queued: true,
            estimated_wait_secs: Some(min_wait),
        }
    }

    /// Get the fallback chain for a task type.
    pub fn get_fallback_chain(&self, task_type: &TaskType) -> Vec<String> {
        self.fallback_chains.get(task_type).cloned().unwrap_or_default()
    }

    /// Get the strength mapping for a task type.
    pub fn get_task_strengths(&self, task_type: &TaskType) -> Vec<ModelStrength> {
        self.task_strengths.get(task_type).cloned().unwrap_or_else(|| vec![ModelStrength::General])
    }
}
