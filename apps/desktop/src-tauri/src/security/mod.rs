use std::collections::HashMap;
use std::path::Path;
use std::sync::OnceLock;

static DOTENV_SECRETS: OnceLock<Vec<(String, String)>> = OnceLock::new();

const SENSITIVE_KEYS: &[&str] = &[
    "GEMINI_API_KEY",
    "GEMINI_API_KEYS",
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "ELEVENLABS_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "META_PAGE_ACCESS_TOKEN",
    "YOUTUBE_REFRESH_TOKEN",
    "PUBLISHER_WEBHOOK_SECRET",
];

/// Loads `.env.local` secrets into memory strictly for log/error redaction (never logs or exposes them).
pub fn init_secret_redactor(repo_root: &Path) {
    let env_path = repo_root.join(".env.local");
    let mut pairs: Vec<(String, String)> = Vec::new();
    if let Ok(raw) = std::fs::read_to_string(&env_path) {
        let mut map = HashMap::new();
        for line in raw.lines() {
            let s = line.trim();
            if s.is_empty() || s.starts_with('#') {
                continue;
            }
            if let Some((k, v)) = s.split_once('=') {
                let key = k.trim().to_string();
                let val = v.trim().trim_matches('"').trim_matches('\'').to_string();
                if !val.is_empty() {
                    map.insert(key, val);
                }
            }
        }
        for key in SENSITIVE_KEYS {
            if let Some(val) = map.get(*key) {
                for part in val.split(',') {
                    let p = part.trim();
                    if p.len() >= 8 {
                        pairs.push(((*key).to_string(), p.to_string()));
                    }
                }
            }
        }
    }
    let _ = DOTENV_SECRETS.set(pairs);
}

fn redact_token_patterns(input: &str) -> String {
    // Pattern-based safety net for Google (`AIza...`), Meta (`EAA...`), Groq (`gsk_...`),
    // OpenRouter (`sk-or-v1-...`), Google OAuth (`ya29....`), and Telegram bot tokens (`123456789:ABC...`).
    let mut result = String::with_capacity(input.len());
    let chars: Vec<char> = input.chars().collect();
    let n = chars.len();
    let mut i = 0;

    let prefixes: &[(&str, &str)] = &[
        ("AIza", "[REDACTED:GOOGLE_KEY]"),
        ("EAAP", "[REDACTED:META_TOKEN]"),
        ("EAAG", "[REDACTED:META_TOKEN]"),
        ("EAA", "[REDACTED:META_TOKEN]"),
        ("gsk_", "[REDACTED:GROQ_KEY]"),
        ("sk-or-v1-", "[REDACTED:OPENROUTER_KEY]"),
        ("ya29.", "[REDACTED:OAUTH_TOKEN]"),
        ("1//0", "[REDACTED:REFRESH_TOKEN]"),
    ];

    'outer: while i < n {
        let tail: String = chars[i..(i + 12).min(n)].iter().collect();
        for (pfx, replacement) in prefixes {
            if tail.starts_with(pfx) {
                let mut end = i + pfx.chars().count();
                while end < n
                    && (chars[end].is_ascii_alphanumeric()
                        || matches!(chars[end], '_' | '-' | '.'))
                {
                    end += 1;
                }
                if end - i >= 20 {
                    result.push_str(replacement);
                    i = end;
                    continue 'outer;
                }
            }
        }

        // Telegram bot token pattern: 8..12 digits + ':' + >=25 base64url chars
        if chars[i].is_ascii_digit() && (i == 0 || !chars[i - 1].is_ascii_alphanumeric()) {
            let mut d_end = i;
            while d_end < n && chars[d_end].is_ascii_digit() {
                d_end += 1;
            }
            let d_len = d_end - i;
            if (8..=12).contains(&d_len) && d_end < n && chars[d_end] == ':' {
                let mut t_end = d_end + 1;
                while t_end < n
                    && (chars[t_end].is_ascii_alphanumeric() || matches!(chars[t_end], '_' | '-'))
                {
                    t_end += 1;
                }
                if t_end - (d_end + 1) >= 25 {
                    result.push_str("[REDACTED:TELEGRAM_BOT_TOKEN]");
                    i = t_end;
                    continue 'outer;
                }
            }
        }

        result.push(chars[i]);
        i += 1;
    }
    result
}

/// Automatic secret & credential redaction before any error or info message hits logs or UI.
pub fn redact_secrets(input: &str) -> String {
    let mut out = input.to_string();
    for env_key in SENSITIVE_KEYS {
        if let Ok(secret) = std::env::var(env_key) {
            for part in secret.split(',') {
                let trimmed = part.trim();
                if trimmed.len() >= 6 {
                    out = out.replace(trimmed, &format!("[REDACTED:{env_key}]"));
                }
            }
        }
    }
    if let Some(dotenv_list) = DOTENV_SECRETS.get() {
        for (key, secret) in dotenv_list {
            if secret.len() >= 6 {
                out = out.replace(secret, &format!("[REDACTED:{key}]"));
            }
        }
    }
    redact_token_patterns(&out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn redacts_configured_secret() {
        std::env::set_var("GEMINI_API_KEY", "AIzaTestSecretValue1234567890");
        let cleaned = redact_secrets("Request failed with key AIzaTestSecretValue1234567890");
        assert!(!cleaned.contains("AIzaTestSecretValue1234567890"));
        assert!(cleaned.contains("[REDACTED:GEMINI_API_KEY]"));
        std::env::remove_var("GEMINI_API_KEY");
    }

    #[test]
    fn redacts_unconfigured_token_patterns() {
        let raw = "err AIzaSyDummyPatternKey1234567890abcdef and bot 1234567890:AAHabcdefghijklmnopqrstuvwxyz12345 and EAAP1234567890abcdefghijklmnop";
        let cleaned = redact_secrets(raw);
        assert!(!cleaned.contains("AIzaSyDummy"));
        assert!(!cleaned.contains("AAHabcdefgh"));
        assert!(!cleaned.contains("EAAP1234567890"));
        assert!(cleaned.contains("[REDACTED:GOOGLE_KEY]"));
        assert!(cleaned.contains("[REDACTED:TELEGRAM_BOT_TOKEN]"));
        assert!(cleaned.contains("[REDACTED:META_TOKEN]"));
    }
}
