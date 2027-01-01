/// Automatic secret & credential redaction before any error or info message hits logs or UI.
pub fn redact_secrets(input: &str) -> String {
    let mut out = input.to_string();
    for env_key in [
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "OPENROUTER_API_KEY",
        "ELEVENLABS_API_KEY",
        "TELEGRAM_BOT_TOKEN",
        "PUBLISHER_WEBHOOK_SECRET",
    ] {
        if let Ok(secret) = std::env::var(env_key) {
            let trimmed = secret.trim();
            if trimmed.len() >= 6 {
                out = out.replace(trimmed, &format!("[REDACTED:{env_key}]"));
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn redacts_configured_secret() {
        std::env::set_var("GEMINI_API_KEY", "AIzaTestSecretValue123");
        let cleaned = redact_secrets("Request failed with key AIzaTestSecretValue123");
        assert!(!cleaned.contains("AIzaTestSecretValue123"));
        assert!(cleaned.contains("[REDACTED:GEMINI_API_KEY]"));
        std::env::remove_var("GEMINI_API_KEY");
    }
}
