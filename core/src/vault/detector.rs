// =============================================================================
// NEXUS Core — API Key Fingerprint Detector
// =============================================================================
// Detects API keys and credentials from 50+ services using regex patterns.
// Each pattern includes: regex, service name, key_type, and confidence level.

use regex::Regex;
use std::sync::LazyLock;

use crate::shared::types::APIKeyDetection;

/// A single detection pattern for an API key or credential.
#[derive(Debug, Clone)]
pub struct KeyPattern {
    /// Human-readable name of the service
    pub service: String,
    /// Regex pattern that matches the key
    pub pattern: Regex,
    /// Type of key (api_key, oauth_token, ssh_key, password)
    pub key_type: String,
    /// Confidence level that a match is a real key (0.0–1.0)
    pub confidence: f64,
    /// Whether surrounding context is needed to confirm
    pub needs_context: bool,
}

/// Static collection of all known key patterns.
static KEY_PATTERNS: LazyLock<Vec<KeyPattern>> = LazyLock::new(|| {
    let mut patterns = Vec::new();

    // --- OpenAI ---
    patterns.push(KeyPattern {
        service: "OpenAI".into(),
        pattern: Regex::new(r"sk-[a-zA-Z0-9]{20}T3BlbkFJ[a-zA-Z0-9]{20}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    patterns.push(KeyPattern {
        service: "OpenAI".into(),
        pattern: Regex::new(r"sk-proj-[a-zA-Z0-9_-]{40,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });
    patterns.push(KeyPattern {
        service: "OpenAI".into(),
        pattern: Regex::new(r"sk-[a-zA-Z0-9]{32,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.70,
        needs_context: true,
    });

    // --- Anthropic ---
    patterns.push(KeyPattern {
        service: "Anthropic".into(),
        pattern: Regex::new(r"sk-ant-api03-[a-zA-Z0-9_-]{80,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    patterns.push(KeyPattern {
        service: "Anthropic".into(),
        pattern: Regex::new(r"sk-ant-[a-zA-Z0-9_-]{20,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.80,
        needs_context: true,
    });

    // --- Google AI / Gemini ---
    patterns.push(KeyPattern {
        service: "Google AI".into(),
        pattern: Regex::new(r"AIzaSy[a-zA-Z0-9_-]{33}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- GitHub Personal Access Token ---
    patterns.push(KeyPattern {
        service: "GitHub".into(),
        pattern: Regex::new(r"ghp_[a-zA-Z0-9]{36}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- GitHub Fine-Grained PAT ---
    patterns.push(KeyPattern {
        service: "GitHub".into(),
        pattern: Regex::new(r"github_pat_[a-zA-Z0-9_]{22}_[a-zA-Z0-9]{59}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- GitHub OAuth ---
    patterns.push(KeyPattern {
        service: "GitHub".into(),
        pattern: Regex::new(r"gho_[a-zA-Z0-9]{36}").unwrap(),
        key_type: "oauth_token".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- GitHub Device Code ---
    patterns.push(KeyPattern {
        service: "GitHub".into(),
        pattern: Regex::new(r"ghu_[a-zA-Z0-9]{36}").unwrap(),
        key_type: "oauth_token".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- GitHub Refresh Token ---
    patterns.push(KeyPattern {
        service: "GitHub".into(),
        pattern: Regex::new(r"ghr_[a-zA-Z0-9]{36}").unwrap(),
        key_type: "oauth_token".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- AWS Access Key ID ---
    patterns.push(KeyPattern {
        service: "AWS".into(),
        pattern: Regex::new(r"(?:A3T[A-Z0-9]|AKIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|ASIA)[A-Z0-9]{16}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });
    // --- AWS Secret Access Key ---
    patterns.push(KeyPattern {
        service: "AWS".into(),
        pattern: Regex::new(r"(?i)aws(.{0,20})?(?-i)[A-Za-z0-9/+=]{40}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.60,
        needs_context: true,
    });

    // --- Stripe Secret Key (Live) ---
    patterns.push(KeyPattern {
        service: "Stripe".into(),
        pattern: Regex::new(r"sk_live_[a-zA-Z0-9]{24,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- Stripe Secret Key (Test) ---
    patterns.push(KeyPattern {
        service: "Stripe".into(),
        pattern: Regex::new(r"sk_test_[a-zA-Z0-9]{24,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- Stripe Publishable Key (Live) ---
    patterns.push(KeyPattern {
        service: "Stripe".into(),
        pattern: Regex::new(r"pk_live_[a-zA-Z0-9]{24,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });
    // --- Stripe Publishable Key (Test) ---
    patterns.push(KeyPattern {
        service: "Stripe".into(),
        pattern: Regex::new(r"pk_test_[a-zA-Z0-9]{24,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- Slack Bot Token ---
    patterns.push(KeyPattern {
        service: "Slack".into(),
        pattern: Regex::new(r"xoxb-[a-zA-Z0-9-]{10,}-[a-zA-Z0-9-]{10,}-[a-zA-Z0-9-]{20,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- Slack User Token ---
    patterns.push(KeyPattern {
        service: "Slack".into(),
        pattern: Regex::new(r"xoxp-[a-zA-Z0-9-]{10,}-[a-zA-Z0-9-]{10,}-[a-zA-Z0-9-]{20,}").unwrap(),
        key_type: "oauth_token".into(),
        confidence: 0.95,
        needs_context: false,
    });
    // --- Slack Webhook ---
    patterns.push(KeyPattern {
        service: "Slack".into(),
        pattern: Regex::new(r"https://hooks\.slack\.com/services/T[a-zA-Z0-9]+/B[a-zA-Z0-9]+/[a-zA-Z0-9]+").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- Notion ---
    patterns.push(KeyPattern {
        service: "Notion".into(),
        pattern: Regex::new(r"(?:secret_)?[a-zA-Z0-9]{43}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.50,
        needs_context: true,
    });

    // --- DeepSeek ---
    patterns.push(KeyPattern {
        service: "DeepSeek".into(),
        pattern: Regex::new(r"sk-[a-f0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.70,
        needs_context: true,
    });

    // --- Groq ---
    patterns.push(KeyPattern {
        service: "Groq".into(),
        pattern: Regex::new(r"gsk_[a-zA-Z0-9]{52}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- HuggingFace ---
    patterns.push(KeyPattern {
        service: "HuggingFace".into(),
        pattern: Regex::new(r"hf_[a-zA-Z0-9]{34}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- Vercel ---
    patterns.push(KeyPattern {
        service: "Vercel".into(),
        pattern: Regex::new(r"(?:vercel_|VERCEL_)?[a-zA-Z0-9]{24,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.50,
        needs_context: true,
    });

    // --- Cloudflare ---
    patterns.push(KeyPattern {
        service: "Cloudflare".into(),
        pattern: Regex::new(r"(?:v1\.0-[a-f0-9]{24}-|[a-f0-9]{37})").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.55,
        needs_context: true,
    });
    patterns.push(KeyPattern {
        service: "Cloudflare".into(),
        pattern: Regex::new(r"CF_API_KEY[a-zA-Z0-9_]*[=:]\s*[a-f0-9]{37}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.85,
        needs_context: false,
    });

    // --- MongoDB ---
    patterns.push(KeyPattern {
        service: "MongoDB".into(),
        pattern: Regex::new(r"mongodb(?:\+srv)?://[a-zA-Z0-9_:.-]+@[a-zA-Z0-9.:/-]+").unwrap(),
        key_type: "password".into(),
        confidence: 0.85,
        needs_context: false,
    });

    // --- PostgreSQL ---
    patterns.push(KeyPattern {
        service: "PostgreSQL".into(),
        pattern: Regex::new(r"postgres(?:ql)?://[a-zA-Z0-9_:.-]+@[a-zA-Z0-9.:/-]+").unwrap(),
        key_type: "password".into(),
        confidence: 0.85,
        needs_context: false,
    });

    // --- SSH Private Key ---
    patterns.push(KeyPattern {
        service: "SSH".into(),
        pattern: Regex::new(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----").unwrap(),
        key_type: "ssh_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- Docker Hub ---
    patterns.push(KeyPattern {
        service: "Docker Hub".into(),
        pattern: Regex::new(r"(?i)docker(.{0,20})?(?-i)[a-zA-Z0-9]{20,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.45,
        needs_context: true,
    });

    // --- npm Token ---
    patterns.push(KeyPattern {
        service: "npm".into(),
        pattern: Regex::new(r"(?://registry\.npmjs\.org/:_authToken=|npm_[a-zA-Z0-9]{36,})").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- PyPI Token ---
    patterns.push(KeyPattern {
        service: "PyPI".into(),
        pattern: Regex::new(r"pypi-[a-zA-Z0-9_-]{40,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- Google OAuth ---
    patterns.push(KeyPattern {
        service: "Google OAuth".into(),
        pattern: Regex::new(r"[0-9]+-[a-zA-Z0-9_]{32}\.apps\.googleusercontent\.com").unwrap(),
        key_type: "oauth_token".into(),
        confidence: 0.85,
        needs_context: false,
    });

    // --- Firebase ---
    patterns.push(KeyPattern {
        service: "Firebase".into(),
        pattern: Regex::new(r"AAAA[a-zA-Z0-9_-]{7}:[a-zA-Z0-9_-]{140}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- Supabase ---
    patterns.push(KeyPattern {
        service: "Supabase".into(),
        pattern: Regex::new(r"eyJ[a-zA-Z0-9_-]{20,}\.eyJ[a-zA-Z0-9_-]{20,}\.[a-zA-Z0-9_-]{20,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.70,
        needs_context: true,
    });

    // --- Linear ---
    patterns.push(KeyPattern {
        service: "Linear".into(),
        pattern: Regex::new(r"lin_api_[a-zA-Z0-9]{40}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- Jira ---
    patterns.push(KeyPattern {
        service: "Jira".into(),
        pattern: Regex::new(r"(?i)jira(.{0,20})?[a-zA-Z0-9]{24,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.50,
        needs_context: true,
    });

    // --- Shopify ---
    patterns.push(KeyPattern {
        service: "Shopify".into(),
        pattern: Regex::new(r"shpat_[a-f0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });
    patterns.push(KeyPattern {
        service: "Shopify".into(),
        pattern: Regex::new(r"shpca_[a-f0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- Twilio ---
    patterns.push(KeyPattern {
        service: "Twilio".into(),
        pattern: Regex::new(r"SK[a-f0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.80,
        needs_context: false,
    });

    // --- SendGrid ---
    patterns.push(KeyPattern {
        service: "SendGrid".into(),
        pattern: Regex::new(r"SG\.[a-zA-Z0-9_-]{22}\.[a-zA-Z0-9_-]{43}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- Mailgun ---
    patterns.push(KeyPattern {
        service: "Mailgun".into(),
        pattern: Regex::new(r"key-[a-f0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- DigitalOcean ---
    patterns.push(KeyPattern {
        service: "DigitalOcean".into(),
        pattern: Regex::new(r"dop_v1_[a-f0-9]{64}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- Heroku ---
    patterns.push(KeyPattern {
        service: "Heroku".into(),
        pattern: Regex::new(r"(?i)heroku(.{0,20})?[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.70,
        needs_context: true,
    });

    // --- Azure ---
    patterns.push(KeyPattern {
        service: "Azure".into(),
        pattern: Regex::new(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.40,
        needs_context: true,
    });

    // --- NVIDIA ---
    patterns.push(KeyPattern {
        service: "NVIDIA".into(),
        pattern: Regex::new(r"nvapi-[a-zA-Z0-9_-]{40,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.90,
        needs_context: false,
    });

    // --- Together AI ---
    patterns.push(KeyPattern {
        service: "Together AI".into(),
        pattern: Regex::new(r"[a-f0-9]{64}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.40,
        needs_context: true,
    });
    patterns.push(KeyPattern {
        service: "Together AI".into(),
        pattern: Regex::new(r"(?i)together(.{0,20})?[a-f0-9]{64}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.85,
        needs_context: false,
    });

    // --- Cohere ---
    patterns.push(KeyPattern {
        service: "Cohere".into(),
        pattern: Regex::new(r"[a-zA-Z0-9]{40}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.30,
        needs_context: true,
    });

    // --- Mistral ---
    patterns.push(KeyPattern {
        service: "Mistral".into(),
        pattern: Regex::new(r"(?i)mistral(.{0,20})?[a-zA-Z0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.75,
        needs_context: true,
    });

    // --- Replicate ---
    patterns.push(KeyPattern {
        service: "Replicate".into(),
        pattern: Regex::new(r"r8_[a-zA-Z0-9]{30,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- ElevenLabs ---
    patterns.push(KeyPattern {
        service: "ElevenLabs".into(),
        pattern: Regex::new(r"[a-f0-9]{32}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.30,
        needs_context: true,
    });

    // --- Perplexity ---
    patterns.push(KeyPattern {
        service: "Perplexity".into(),
        pattern: Regex::new(r"pplx-[a-f0-9]{48}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- OpenRouter ---
    patterns.push(KeyPattern {
        service: "OpenRouter".into(),
        pattern: Regex::new(r"sk-or-[a-f0-9-]{40,}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    // --- Google AI Studio ---
    patterns.push(KeyPattern {
        service: "Google AI Studio".into(),
        pattern: Regex::new(r"AIzaSy[a-zA-Z0-9_-]{33}").unwrap(),
        key_type: "api_key".into(),
        confidence: 0.95,
        needs_context: false,
    });

    patterns
});

/// Scan a text string for API keys and credentials.
/// Returns a list of detections sorted by confidence (highest first).
pub fn detect_keys(text: &str) -> Vec<APIKeyDetection> {
    let mut detections = Vec::new();

    for pattern in KEY_PATTERNS.iter() {
        if let Some(_mat) = pattern.pattern.find(text) {
            detections.push(APIKeyDetection {
                detected_service: pattern.service.clone(),
                key_pattern: pattern.pattern.to_string(),
                confidence: pattern.confidence,
                needs_context: pattern.needs_context,
            });
        }
    }

    // Sort by confidence descending
    detections.sort_by(|a, b| b.confidence.partial_cmp(&a.confidence).unwrap_or(std::cmp::Ordering::Equal));

    // Remove duplicate service entries, keeping highest confidence
    let mut seen_services = std::collections::HashSet::new();
    detections.retain(|d| seen_services.insert(d.detected_service.clone()));

    detections
}

/// Check if a specific string looks like an API key for a given service.
pub fn is_key_for_service(text: &str, service: &str) -> bool {
    KEY_PATTERNS
        .iter()
        .any(|p| p.service.eq_ignore_ascii_case(service) && p.pattern.is_match(text))
}

/// Get all registered service names.
pub fn list_services() -> Vec<String> {
    let mut services: Vec<String> = KEY_PATTERNS
        .iter()
        .map(|p| p.service.clone())
        .collect();
    services.sort();
    services.dedup();
    services
}

/// Get patterns for a specific service.
pub fn get_patterns_for_service(service: &str) -> Vec<&KeyPattern> {
    KEY_PATTERNS
        .iter()
        .filter(|p| p.service.eq_ignore_ascii_case(service))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_detect_ssh_key() {
        let text = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA";
        let detections = detect_keys(text);
        let ssh = detections.iter().find(|d| d.detected_service == "SSH");
        assert!(ssh.is_some());
    }

    #[test]
    fn test_no_false_positive_on_plain_text() {
        let text = "Hello, this is a normal sentence with no secrets.";
        let detections = detect_keys(text);
        let high_confidence: Vec<_> = detections.iter().filter(|d| d.confidence > 0.8).collect();
        assert!(high_confidence.is_empty());
    }

    #[test]
    fn test_list_services() {
        let services = list_services();
        assert!(services.len() > 20);
        assert!(services.contains(&"OpenAI".to_string()));
        assert!(services.contains(&"GitHub".to_string()));
    }

    #[test]
    fn test_get_patterns_for_service() {
        let patterns = get_patterns_for_service("OpenAI");
        assert!(!patterns.is_empty());
    }
}
