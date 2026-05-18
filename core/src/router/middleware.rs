// =============================================================================
// NEXUS Core — Auth, CORS, Logging Middleware
// =============================================================================
// Provides middleware for JWT authentication, CORS handling, and request logging.

use axum::{
    extract::Request,
    http::{HeaderValue, Method, StatusCode},
    middleware::Next,
    response::{IntoResponse, Response},
};
use jsonwebtoken::{decode, DecodingKey, Validation, Algorithm};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use tower_http::cors::CorsLayer;

/// JWT claims structure.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Claims {
    pub sub: String,
    pub exp: usize,
    pub iat: usize,
    pub iss: String,
    pub role: String,
}

/// Build a CORS layer from configuration.
pub fn cors_layer(origins: &[String]) -> CorsLayer {
    let cors = if origins.len() == 1 && origins[0] == "*" {
        CorsLayer::very_permissive()
    } else {
        let allowed: Vec<HeaderValue> = origins
            .iter()
            .filter_map(|o| o.parse().ok())
            .collect();

        CorsLayer::new()
            .allow_origin(allowed)
            .allow_methods([
                Method::GET,
                Method::POST,
                Method::PUT,
                Method::DELETE,
                Method::PATCH,
                Method::OPTIONS,
            ])
            .allow_headers(tower_http::cors::Any)
    };

    cors
}

/// JWT authentication middleware state.
#[derive(Debug, Clone)]
pub struct AuthState {
    pub jwt_secret: String,
    pub jwt_issuer: String,
}

/// JWT authentication middleware.
pub async fn auth_middleware(
    axum::extract::State(state): axum::extract::State<AuthState>,
    mut request: Request,
    next: Next,
) -> Response {
    // Skip auth for health check and login endpoints
    let path = request.uri().path().to_string();
    if path == "/api/health" || path == "/api/auth/login" || path == "/api/auth/register" {
        return next.run(request).await;
    }

    // Skip auth for WebSocket upgrade requests
    if let Some(upgrade) = request.headers().get("upgrade") {
        if upgrade.to_str().unwrap_or("") == "websocket" {
            return next.run(request).await;
        }
    }

    // Extract the Authorization header
    let auth_header = request
        .headers()
        .get("Authorization")
        .and_then(|v| v.to_str().ok());

    let token = match auth_header {
        Some(header) => {
            if header.starts_with("Bearer ") {
                &header[7..]
            } else {
                return (StatusCode::UNAUTHORIZED, "Missing Bearer token").into_response();
            }
        }
        None => {
            return (StatusCode::UNAUTHORIZED, "Missing Authorization header").into_response();
        }
    };

    // Validate the JWT token
    let mut validation = Validation::new(Algorithm::HS256);
    validation.iss = Some(HashSet::from([state.jwt_issuer.clone()]));
    validation.validate_aud = false;

    match decode::<Claims>(token, &DecodingKey::from_secret(state.jwt_secret.as_bytes()), &validation) {
        Ok(token_data) => {
            // Add claims to request extensions for downstream handlers
            request.extensions_mut().insert(token_data.claims);
            next.run(request).await
        }
        Err(e) => {
            tracing::warn!(error = %e, "JWT validation failed");
            (StatusCode::UNAUTHORIZED, format!("Invalid token: {}", e)).into_response()
        }
    }
}

/// Generate a JWT token.
pub fn generate_token(
    secret: &str,
    issuer: &str,
    user_id: &str,
    role: &str,
    expiration_secs: u64,
) -> Result<String, String> {
    let now = chrono::Utc::now();
    let claims = Claims {
        sub: user_id.to_string(),
        exp: (now + chrono::Duration::seconds(expiration_secs as i64)).timestamp() as usize,
        iat: now.timestamp() as usize,
        iss: issuer.to_string(),
        role: role.to_string(),
    };

    jsonwebtoken::encode(
        &jsonwebtoken::Header::default(),
        &claims,
        &jsonwebtoken::EncodingKey::from_secret(secret.as_bytes()),
    )
    .map_err(|e| format!("Token generation failed: {}", e))
}

/// Request logging middleware.
pub async fn logging_middleware(request: Request, next: Next) -> Response {
    let method = request.method().clone();
    let uri = request.uri().clone();
    let start = std::time::Instant::now();

    let response = next.run(request).await;

    let elapsed = start.elapsed();
    let status = response.status();

    tracing::info!(
        method = %method,
        uri = %uri,
        status = %status.as_u16(),
        elapsed_ms = elapsed.as_millis() as u64,
        "Request completed"
    );

    response
}
