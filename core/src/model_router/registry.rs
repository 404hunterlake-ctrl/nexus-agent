// =============================================================================
// NEXUS Core — Model Registry
// =============================================================================
// Manages the catalog of available models with capabilities, costs, and metadata.
// Supports dynamic registration and lookup by model ID, provider, or strength.

use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;

use crate::shared::types::{ModelInfo, ModelStrength, ModelTier};
use crate::model_router::free_tiers;

/// Model registry error type.
#[derive(Debug)]
pub enum RegistryError {
    ModelNotFound(String),
    ModelAlreadyExists(String),
}

impl std::fmt::Display for RegistryError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            RegistryError::ModelNotFound(id) => write!(f, "Model not found: {}", id),
            RegistryError::ModelAlreadyExists(id) => write!(f, "Model already exists: {}", id),
        }
    }
}

impl std::error::Error for RegistryError {}

/// The model registry stores and provides access to all available models.
#[derive(Debug)]
pub struct ModelRegistry {
    models: HashMap<String, ModelInfo>,
}

impl ModelRegistry {
    /// Create a new empty registry.
    pub fn new() -> Self {
        Self {
            models: HashMap::new(),
        }
    }

    /// Create a registry pre-loaded with all free tier models.
    pub fn with_free_tiers() -> Self {
        let mut registry = Self::new();
        for model in free_tiers::get_free_tier_models() {
            registry.models.insert(model.model_id.clone(), model);
        }
        tracing::info!("Loaded {} free tier models into registry", registry.models.len());
        registry
    }

    /// Create a shared (Arc<RwLock<>>) registry pre-loaded with free tiers.
    pub fn shared() -> Arc<RwLock<Self>> {
        Arc::new(RwLock::new(Self::with_free_tiers()))
    }

    /// Register a new model in the registry.
    pub fn register(&mut self, model: ModelInfo) -> Result<(), RegistryError> {
        if self.models.contains_key(&model.model_id) {
            return Err(RegistryError::ModelAlreadyExists(model.model_id.clone()));
        }
        tracing::info!(model_id = %model.model_id, provider = %model.provider, "Registered model");
        self.models.insert(model.model_id.clone(), model);
        Ok(())
    }

    /// Update an existing model's information.
    pub fn update(&mut self, model: ModelInfo) -> Result<(), RegistryError> {
        if !self.models.contains_key(&model.model_id) {
            return Err(RegistryError::ModelNotFound(model.model_id.clone()));
        }
        self.models.insert(model.model_id.clone(), model);
        Ok(())
    }

    /// Unregister a model from the registry.
    pub fn unregister(&mut self, model_id: &str) -> Result<ModelInfo, RegistryError> {
        self.models.remove(model_id).ok_or_else(|| RegistryError::ModelNotFound(model_id.to_string()))
    }

    /// Get a model by its ID.
    pub fn get(&self, model_id: &str) -> Option<&ModelInfo> {
        self.models.get(model_id)
    }

    /// List all registered models.
    pub fn list_all(&self) -> Vec<&ModelInfo> {
        self.models.values().collect()
    }

    /// List models by provider.
    pub fn list_by_provider(&self, provider: &str) -> Vec<&ModelInfo> {
        self.models
            .values()
            .filter(|m| m.provider.eq_ignore_ascii_case(provider))
            .collect()
    }

    /// List models by tier.
    pub fn list_by_tier(&self, tier: &ModelTier) -> Vec<&ModelInfo> {
        self.models
            .values()
            .filter(|m| &m.tier == tier)
            .collect()
    }

    /// List models that have a specific strength.
    pub fn list_by_strength(&self, strength: &ModelStrength) -> Vec<&ModelInfo> {
        self.models
            .values()
            .filter(|m| m.strength.contains(strength))
            .collect()
    }

    /// List all available (not disabled) models.
    pub fn list_available(&self) -> Vec<&ModelInfo> {
        self.models.values().filter(|m| m.available).collect()
    }

    /// Set a model's availability.
    pub fn set_availability(&mut self, model_id: &str, available: bool) -> Result<(), RegistryError> {
        let model = self.models.get_mut(model_id)
            .ok_or_else(|| RegistryError::ModelNotFound(model_id.to_string()))?;
        model.available = available;
        tracing::info!(model_id = model_id, available = available, "Updated model availability");
        Ok(())
    }

    /// Get the total count of registered models.
    pub fn count(&self) -> usize {
        self.models.len()
    }

    /// Get the count of available models.
    pub fn available_count(&self) -> usize {
        self.models.values().filter(|m| m.available).count()
    }
}
