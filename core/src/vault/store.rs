// =============================================================================
// NEXUS Core — Vault Store
// =============================================================================
// CRUD operations for encrypted vault entries. All values are encrypted
// before storage and decrypted on retrieval.

use sqlx::SqlitePool;
use std::sync::Arc;

use crate::shared::types::{VaultEntry, KeyType};
use crate::vault::encryptor::VaultEncryptor;
use crate::db::queries;

/// Vault store error type.
#[derive(Debug)]
pub enum VaultStoreError {
    EncryptionError(String),
    DatabaseError(String),
    NotFound(String),
    InvalidKeyType(String),
}

impl std::fmt::Display for VaultStoreError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            VaultStoreError::EncryptionError(msg) => write!(f, "Vault encryption error: {}", msg),
            VaultStoreError::DatabaseError(msg) => write!(f, "Vault database error: {}", msg),
            VaultStoreError::NotFound(msg) => write!(f, "Vault entry not found: {}", msg),
            VaultStoreError::InvalidKeyType(msg) => write!(f, "Invalid key type: {}", msg),
        }
    }
}

impl std::error::Error for VaultStoreError {}

impl From<sqlx::Error> for VaultStoreError {
    fn from(err: sqlx::Error) -> Self {
        VaultStoreError::DatabaseError(err.to_string())
    }
}

/// Vault store manages encrypted credential storage.
#[derive(Debug)]
pub struct VaultStore {
    pool: Arc<SqlitePool>,
    encryptor: Arc<VaultEncryptor>,
}

impl VaultStore {
    /// Create a new vault store.
    pub fn new(pool: Arc<SqlitePool>, encryptor: Arc<VaultEncryptor>) -> Self {
        Self { pool, encryptor }
    }

    /// Store a new encrypted credential in the vault.
    pub async fn store(
        &self,
        service: &str,
        key_type: &str,
        plain_value: &str,
    ) -> Result<String, VaultStoreError> {
        let id = uuid::Uuid::new_v4().to_string();
        let encrypted = self
            .encryptor
            .encrypt(plain_value)
            .map_err(|e| VaultStoreError::EncryptionError(e.to_string()))?;

        queries::create_vault_entry(&self.pool, &id, service, key_type, &encrypted)
            .await
            .map_err(|e| VaultStoreError::DatabaseError(e.to_string()))?;

        tracing::info!(service = service, key_type = key_type, "Stored vault entry");
        Ok(id)
    }

    /// Retrieve and decrypt a vault entry by ID.
    pub async fn retrieve(&self, id: &str) -> Result<VaultEntry, VaultStoreError> {
        let row = queries::get_vault_entry(&self.pool, id)
            .await
            .map_err(|e| VaultStoreError::DatabaseError(e.to_string()))?
            .ok_or_else(|| VaultStoreError::NotFound(id.to_string()))?;

        // Update last_used timestamp
        let _ = queries::update_vault_last_used(&self.pool, id).await;

        Ok(VaultEntry {
            id: row.id,
            service: row.service,
            key_type: parse_key_type(&row.key_type),
            encrypted_value: row.encrypted_value,
            created_at: row.created_at,
            last_used: row.last_used.unwrap_or_default(),
            last_verified: row.last_verified.unwrap_or_default(),
            is_valid: row.is_valid != 0,
        })
    }

    /// Decrypt a vault entry's value. Returns the plaintext.
    pub async fn decrypt_value(&self, id: &str) -> Result<String, VaultStoreError> {
        let row = queries::get_vault_entry(&self.pool, id)
            .await
            .map_err(|e| VaultStoreError::DatabaseError(e.to_string()))?
            .ok_or_else(|| VaultStoreError::NotFound(id.to_string()))?;

        self.encryptor
            .decrypt(&row.encrypted_value)
            .map_err(|e| VaultStoreError::EncryptionError(e.to_string()))
    }

    /// List all vault entries (without decrypting values).
    pub async fn list_all(&self) -> Result<Vec<VaultEntry>, VaultStoreError> {
        let rows = queries::list_vault_entries(&self.pool)
            .await
            .map_err(|e| VaultStoreError::DatabaseError(e.to_string()))?;

        Ok(rows
            .into_iter()
            .map(|row| VaultEntry {
                id: row.id,
                service: row.service,
                key_type: parse_key_type(&row.key_type),
                encrypted_value: row.encrypted_value,
                created_at: row.created_at,
                last_used: row.last_used.unwrap_or_default(),
                last_verified: row.last_verified.unwrap_or_default(),
                is_valid: row.is_valid != 0,
            })
            .collect())
    }

    /// Verify a vault entry's credential by marking it valid/invalid.
    pub async fn verify(&self, id: &str, is_valid: bool) -> Result<(), VaultStoreError> {
        queries::update_vault_validity(&self.pool, id, is_valid)
            .await
            .map_err(|e| VaultStoreError::DatabaseError(e.to_string()))?;
        tracing::info!(id = id, is_valid = is_valid, "Updated vault entry validity");
        Ok(())
    }

    /// Delete a vault entry permanently.
    pub async fn delete(&self, id: &str) -> Result<(), VaultStoreError> {
        queries::delete_vault_entry(&self.pool, id)
            .await
            .map_err(|e| VaultStoreError::DatabaseError(e.to_string()))?;
        tracing::info!(id = id, "Deleted vault entry");
        Ok(())
    }

    /// Get entries by service name.
    pub async fn get_by_service(&self, service: &str) -> Result<Vec<VaultEntry>, VaultStoreError> {
        let all = self.list_all().await?;
        Ok(all.into_iter().filter(|e| e.service == service).collect())
    }

    /// Get a decrypted value by service name (returns the first match).
    pub async fn get_decrypted_by_service(&self, service: &str) -> Result<Option<String>, VaultStoreError> {
        let entries = self.get_by_service(service).await?;
        if let Some(entry) = entries.into_iter().find(|e| e.is_valid) {
            let decrypted = self.encryptor
                .decrypt(&entry.encrypted_value)
                .map_err(|e| VaultStoreError::EncryptionError(e.to_string()))?;
            // Update last_used
            let _ = queries::update_vault_last_used(&self.pool, &entry.id).await;
            Ok(Some(decrypted))
        } else {
            Ok(None)
        }
    }
}

/// Parse a key type string into the KeyType enum.
fn parse_key_type(s: &str) -> KeyType {
    match s {
        "api_key" => KeyType::ApiKey,
        "oauth_token" => KeyType::OauthToken,
        "ssh_key" => KeyType::SshKey,
        "password" => KeyType::Password,
        _ => KeyType::ApiKey, // default fallback
    }
}
