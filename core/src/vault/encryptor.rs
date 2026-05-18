// =============================================================================
// NEXUS Core — AES-256-GCM Encryption / Decryption
// =============================================================================
// Provides authenticated encryption using AES-256-GCM for vault secrets.
// All secrets are encrypted before storage and decrypted on retrieval.

use aes_gcm::{
    aead::{Aead, KeyInit, OsRng},
    Aes256Gcm, AeadCore, Nonce,
};
use base64::{Engine, engine::general_purpose::STANDARD as BASE64};

/// Encryption error type.
#[derive(Debug)]
pub enum EncryptorError {
    EncryptionFailed(String),
    DecryptionFailed(String),
    InvalidKeyLength(String),
    InvalidBase64(String),
    InvalidCiphertext(String),
}

impl std::fmt::Display for EncryptorError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            EncryptorError::EncryptionFailed(msg) => write!(f, "Encryption failed: {}", msg),
            EncryptorError::DecryptionFailed(msg) => write!(f, "Decryption failed: {}", msg),
            EncryptorError::InvalidKeyLength(msg) => write!(f, "Invalid key length: {}", msg),
            EncryptorError::InvalidBase64(msg) => write!(f, "Invalid base64: {}", msg),
            EncryptorError::InvalidCiphertext(msg) => write!(f, "Invalid ciphertext: {}", msg),
        }
    }
}

impl std::error::Error for EncryptorError {}

/// AES-256-GCM encryptor for vault secrets.
/// Uses a 32-byte key and generates a random 96-bit nonce for each encryption.
/// The encrypted output format is: base64(nonce || ciphertext || tag)
#[derive(Clone)]
pub struct VaultEncryptor {
    cipher: Aes256Gcm,
}

impl std::fmt::Debug for VaultEncryptor {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("VaultEncryptor")
            .field("cipher", &"<Aes256Gcm>")
            .finish()
    }
}

impl VaultEncryptor {
    /// Create a new encryptor from a 32-byte key.
    pub fn new(key: [u8; 32]) -> Self {
        let cipher = Aes256Gcm::new_from_slice(&key)
            .expect("AES-256-GCM key must be exactly 32 bytes");
        Self { cipher }
    }

    /// Create a new encryptor from a hex-encoded key string.
    pub fn from_hex_key(hex_key: &str) -> Result<Self, EncryptorError> {
        let bytes = hex::decode(hex_key)
            .map_err(|e| EncryptorError::InvalidKeyLength(e.to_string()))?;
        if bytes.len() != 32 {
            return Err(EncryptorError::InvalidKeyLength(format!(
                "Expected 32 bytes, got {}",
                bytes.len()
            )));
        }
        let mut key = [0u8; 32];
        key.copy_from_slice(&bytes);
        Ok(Self::new(key))
    }

    /// Encrypt plaintext and return a base64-encoded string.
    /// Format: base64(nonce[12] || ciphertext_with_tag)
    pub fn encrypt(&self, plaintext: &str) -> Result<String, EncryptorError> {
        let nonce = Aes256Gcm::generate_nonce(&mut OsRng);
        let ciphertext = self
            .cipher
            .encrypt(&nonce, plaintext.as_bytes())
            .map_err(|e| EncryptorError::EncryptionFailed(e.to_string()))?;

        // Combine nonce + ciphertext (which includes the auth tag)
        let mut combined = Vec::with_capacity(nonce.len() + ciphertext.len());
        combined.extend_from_slice(&nonce);
        combined.extend_from_slice(&ciphertext);

        Ok(BASE64.encode(&combined))
    }

    /// Decrypt a base64-encoded ciphertext and return the plaintext.
    pub fn decrypt(&self, encrypted: &str) -> Result<String, EncryptorError> {
        let combined = BASE64
            .decode(encrypted)
            .map_err(|e| EncryptorError::InvalidBase64(e.to_string()))?;

        if combined.len() < 12 {
            return Err(EncryptorError::InvalidCiphertext(
                "Ciphertext too short: must contain at least 12-byte nonce".to_string(),
            ));
        }

        let (nonce_bytes, ciphertext) = combined.split_at(12);
        let nonce = Nonce::from_slice(nonce_bytes);

        let plaintext = self
            .cipher
            .decrypt(nonce, ciphertext)
            .map_err(|e| EncryptorError::DecryptionFailed(e.to_string()))?;

        String::from_utf8(plaintext)
            .map_err(|e| EncryptorError::DecryptionFailed(format!("Invalid UTF-8: {}", e)))
    }

    /// Generate a random 32-byte key as a hex string.
    pub fn generate_key() -> String {
        let key = Aes256Gcm::generate_key(&mut OsRng);
        hex::encode(key)
    }

    /// Hash a value for fingerprinting using a simple XOR-based approach.
    /// For production, replace with proper SHA-256 (requires sha2 crate).
    pub fn hash_for_fingerprint(value: &str) -> String {
        // Simple deterministic hash for fingerprinting
        let mut result = [0u8; 32];
        let bytes = value.as_bytes();
        for (i, &b) in bytes.iter().cycle().take(256).enumerate() {
            result[i % 32] ^= b.wrapping_add(i as u8);
        }
        hex::encode(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_encrypt_decrypt_roundtrip() {
        let key_hex = VaultEncryptor::generate_key();
        let encryptor = VaultEncryptor::from_hex_key(&key_hex).unwrap();
        let plaintext = "sk-test-api-key-12345";
        let encrypted = encryptor.encrypt(plaintext).unwrap();
        let decrypted = encryptor.decrypt(&encrypted).unwrap();
        assert_eq!(plaintext, decrypted);
    }

    #[test]
    fn test_different_nonces_per_encryption() {
        let key_hex = VaultEncryptor::generate_key();
        let encryptor = VaultEncryptor::from_hex_key(&key_hex).unwrap();
        let plaintext = "same-input";
        let enc1 = encryptor.encrypt(plaintext).unwrap();
        let enc2 = encryptor.encrypt(plaintext).unwrap();
        // Same plaintext should produce different ciphertexts (different nonces)
        assert_ne!(enc1, enc2);
    }

    #[test]
    fn test_decrypt_wrong_key_fails() {
        let key1 = VaultEncryptor::generate_key();
        let key2 = VaultEncryptor::generate_key();
        let enc1 = VaultEncryptor::from_hex_key(&key1).unwrap();
        let enc2 = VaultEncryptor::from_hex_key(&key2).unwrap();
        let encrypted = enc1.encrypt("secret").unwrap();
        assert!(enc2.decrypt(&encrypted).is_err());
    }

    #[test]
    fn test_hash_for_fingerprint() {
        let hash1 = VaultEncryptor::hash_for_fingerprint("test-value");
        let hash2 = VaultEncryptor::hash_for_fingerprint("test-value");
        assert_eq!(hash1, hash2);
        let hash3 = VaultEncryptor::hash_for_fingerprint("different-value");
        assert_ne!(hash1, hash3);
    }
}
