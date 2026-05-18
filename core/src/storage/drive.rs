// =============================================================================
// NEXUS Core — AI Storage Drive
// =============================================================================
// Provides file operations for the AI Storage Drive. Manages file metadata
// in SQLite and actual file data on the local filesystem.

use std::path::{Path, PathBuf};
use std::sync::Arc;
use sqlx::SqlitePool;
use tokio::fs;
use chrono::Utc;

use crate::config::StorageConfig;
use crate::db::queries;
use crate::shared::types::StorageFile;

/// Storage drive error type.
#[derive(Debug)]
pub enum DriveError {
    IoError(String),
    DatabaseError(String),
    FileNotFound(String),
    FileTooLarge { requested: u64, max: u64 },
    PathTraversal(String),
    InvalidFileName(String),
}

impl std::fmt::Display for DriveError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            DriveError::IoError(msg) => write!(f, "IO error: {}", msg),
            DriveError::DatabaseError(msg) => write!(f, "Database error: {}", msg),
            DriveError::FileNotFound(id) => write!(f, "File not found: {}", id),
            DriveError::FileTooLarge { requested, max } => {
                write!(f, "File too large: {} bytes (max: {} bytes)", requested, max)
            }
            DriveError::PathTraversal(path) => write!(f, "Path traversal detected: {}", path),
            DriveError::InvalidFileName(name) => write!(f, "Invalid file name: {}", name),
        }
    }
}

impl std::error::Error for DriveError {}

impl From<sqlx::Error> for DriveError {
    fn from(err: sqlx::Error) -> Self {
        DriveError::DatabaseError(err.to_string())
    }
}

impl From<std::io::Error> for DriveError {
    fn from(err: std::io::Error) -> Self {
        DriveError::IoError(err.to_string())
    }
}

/// The AI Storage Drive manages files for agents and users.
#[derive(Debug)]
pub struct StorageDrive {
    pool: Arc<SqlitePool>,
    config: StorageConfig,
}

impl StorageDrive {
    /// Create a new storage drive.
    pub fn new(pool: Arc<SqlitePool>, config: StorageConfig) -> Self {
        Self { pool, config }
    }

    /// Initialize the storage root directory.
    pub async fn initialize(&self) -> Result<(), DriveError> {
        fs::create_dir_all(&self.config.root_dir).await?;
        tracing::info!(root = %self.config.root_dir, "Storage drive initialized");
        Ok(())
    }

    /// Validate that a path does not traverse outside the storage root.
    fn validate_path(&self, path: &str) -> Result<PathBuf, DriveError> {
        let root = Path::new(&self.config.root_dir).canonicalize().unwrap_or_else(|_| PathBuf::from(&self.config.root_dir));
        let full_path = root.join(path);

        // Simple path traversal check
        let full_str = full_path.to_string_lossy();
        if full_str.contains("..") {
            return Err(DriveError::PathTraversal(path.to_string()));
        }

        // Ensure the resolved path is within the root
        if let Some(parent) = full_path.parent() {
            if let Ok(canonical) = parent.canonicalize() {
                if !canonical.starts_with(&root) {
                    return Err(DriveError::PathTraversal(path.to_string()));
                }
            }
        }

        Ok(full_path)
    }

    /// Write a file to the storage drive.
    pub async fn write_file(
        &self,
        filename: &str,
        path: &str,
        content: &[u8],
        mime_type: &str,
        created_by: &str,
        tags: &[String],
    ) -> Result<StorageFile, DriveError> {
        // Check file size
        if content.len() as u64 > self.config.max_file_size {
            return Err(DriveError::FileTooLarge {
                requested: content.len() as u64,
                max: self.config.max_file_size,
            });
        }

        // Validate filename
        if filename.is_empty() || filename.contains('/') || filename.contains('\\') {
            return Err(DriveError::InvalidFileName(filename.to_string()));
        }

        // Validate and resolve path
        let full_path = self.validate_path(path)?;

        // Ensure the parent directory exists
        if let Some(parent) = full_path.parent() {
            fs::create_dir_all(parent).await?;
        }

        // Write the file content
        fs::write(&full_path, content).await?;

        // Store metadata in database
        let id = uuid::Uuid::new_v4().to_string();
        let tags_json = serde_json::to_string(tags).unwrap_or_else(|_| "[]".to_string());

        queries::create_storage_file(
            &self.pool,
            &id,
            filename,
            path,
            content.len() as i64,
            mime_type,
            created_by,
            &tags_json,
        )
        .await
        .map_err(|e| DriveError::DatabaseError(e.to_string()))?;

        let now = Utc::now().to_rfc3339();
        Ok(StorageFile {
            id,
            filename: filename.to_string(),
            path: path.to_string(),
            size_bytes: content.len() as u64,
            mime_type: mime_type.to_string(),
            created_by: created_by.to_string(),
            created_at: now.clone(),
            modified_at: now,
            tags: tags.to_vec(),
            is_deleted: false,
        })
    }

    /// Read a file's content from the storage drive.
    pub async fn read_file(&self, id: &str) -> Result<(StorageFile, Vec<u8>), DriveError> {
        let row = queries::get_storage_file(&self.pool, id)
            .await
            .map_err(|e| DriveError::DatabaseError(e.to_string()))?
            .ok_or_else(|| DriveError::FileNotFound(id.to_string()))?;

        let full_path = self.validate_path(&row.path)?;
        let content = fs::read(&full_path).await?;

        let tags: Vec<String> = serde_json::from_str(&row.tags).unwrap_or_default();

        let file = StorageFile {
            id: row.id,
            filename: row.filename,
            path: row.path,
            size_bytes: row.size_bytes as u64,
            mime_type: row.mime_type,
            created_by: row.created_by,
            created_at: row.created_at,
            modified_at: row.modified_at,
            tags,
            is_deleted: row.is_deleted != 0,
        };

        Ok((file, content))
    }

    /// Get file metadata without reading the content.
    pub async fn get_file_info(&self, id: &str) -> Result<StorageFile, DriveError> {
        let row = queries::get_storage_file(&self.pool, id)
            .await
            .map_err(|e| DriveError::DatabaseError(e.to_string()))?
            .ok_or_else(|| DriveError::FileNotFound(id.to_string()))?;

        let tags: Vec<String> = serde_json::from_str(&row.tags).unwrap_or_default();

        Ok(StorageFile {
            id: row.id,
            filename: row.filename,
            path: row.path,
            size_bytes: row.size_bytes as u64,
            mime_type: row.mime_type,
            created_by: row.created_by,
            created_at: row.created_at,
            modified_at: row.modified_at,
            tags,
            is_deleted: row.is_deleted != 0,
        })
    }

    /// List all files in the storage drive.
    pub async fn list_files(&self, limit: i64) -> Result<Vec<StorageFile>, DriveError> {
        let rows = queries::list_storage_files(&self.pool, limit)
            .await
            .map_err(|e| DriveError::DatabaseError(e.to_string()))?;

        Ok(rows
            .into_iter()
            .map(|row| {
                let tags: Vec<String> = serde_json::from_str(&row.tags).unwrap_or_default();
                StorageFile {
                    id: row.id,
                    filename: row.filename,
                    path: row.path,
                    size_bytes: row.size_bytes as u64,
                    mime_type: row.mime_type,
                    created_by: row.created_by,
                    created_at: row.created_at,
                    modified_at: row.modified_at,
                    tags,
                    is_deleted: row.is_deleted != 0,
                }
            })
            .collect())
    }

    /// Soft-delete a file (marks as deleted in DB, keeps on disk).
    pub async fn delete_file(&self, id: &str) -> Result<(), DriveError> {
        queries::soft_delete_storage_file(&self.pool, id)
            .await
            .map_err(|e| DriveError::DatabaseError(e.to_string()))?;
        tracing::info!(id = id, "Soft-deleted storage file");
        Ok(())
    }

    /// Get the storage root directory.
    pub fn root_dir(&self) -> &str {
        &self.config.root_dir
    }

    /// Get the maximum file size.
    pub fn max_file_size(&self) -> u64 {
        self.config.max_file_size
    }

    /// Get storage statistics.
    pub async fn get_stats(&self) -> Result<StorageStats, DriveError> {
        let files = queries::list_storage_files(&self.pool, 100000)
            .await
            .map_err(|e| DriveError::DatabaseError(e.to_string()))?;

        let total_files = files.len() as u64;
        let total_size: u64 = files.iter().map(|f| f.size_bytes as u64).sum();

        Ok(StorageStats {
            total_files,
            total_size_bytes: total_size,
            max_file_size: self.config.max_file_size,
        })
    }
}

/// Storage statistics.
#[derive(Debug, Clone, serde::Serialize)]
pub struct StorageStats {
    pub total_files: u64,
    pub total_size_bytes: u64,
    pub max_file_size: u64,
}
