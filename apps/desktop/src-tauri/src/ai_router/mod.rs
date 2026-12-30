use serde::Serialize;

/// Hybrid AI Router contract stub (Phase 2 wires HTTP clients).
/// HARD RULE: Every local Ollama call MUST serialize `"keep_alive": "0s"`
/// so ~2.5-3 GB Unified RAM is reclaimed immediately on Mac Mini M1 (8 GB).
#[allow(dead_code)]
#[derive(Debug, Clone, Serialize)]
pub struct OllamaGeneratePayload {
    pub model: String,
    pub prompt: String,
    pub stream: bool,
    pub keep_alive: &'static str,
}

#[allow(dead_code)]
impl OllamaGeneratePayload {
    pub fn new(model: impl Into<String>, prompt: impl Into<String>) -> Self {
        Self {
            model: model.into(),
            prompt: prompt.into(),
            stream: false,
            keep_alive: "0s",
        }
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct AiRouterStatus {
    pub ollama_base_url: String,
    pub ollama_model: String,
    pub keep_alive_enforced: &'static str,
    pub gemini_configured: bool,
}

pub fn router_status() -> AiRouterStatus {
    let gemini_configured = std::env::var("GEMINI_API_KEY")
        .map(|k| !k.trim().is_empty())
        .unwrap_or(false);
    AiRouterStatus {
        ollama_base_url: std::env::var("OLLAMA_BASE_URL")
            .unwrap_or_else(|_| "http://127.0.0.1:11434".to_string()),
        ollama_model: std::env::var("OLLAMA_MODEL").unwrap_or_else(|_| "qwen3:4b".to_string()),
        keep_alive_enforced: "0s",
        gemini_configured,
    }
}
