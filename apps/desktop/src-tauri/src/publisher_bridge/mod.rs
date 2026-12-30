use serde::Serialize;

/// Publisher Bridge stub connecting `outbox/<job_id>/` bundles to the user's
/// existing local social media auto-publisher via HTTP Webhook or CLI command.
#[derive(Debug, Clone, Serialize)]
pub struct BridgeConfig {
    pub mode: String,
    pub webhook_url: Option<String>,
    pub cli_command: Option<String>,
    pub telegram_enabled: bool,
}

pub fn current_bridge_config() -> BridgeConfig {
    let webhook_url = std::env::var("PUBLISHER_WEBHOOK_URL").ok().filter(|s| !s.is_empty());
    let cli_command = std::env::var("PUBLISHER_CLI_CMD").ok().filter(|s| !s.is_empty());
    let telegram_enabled = std::env::var("TELEGRAM_BOT_TOKEN")
        .ok()
        .map(|s| !s.is_empty())
        .unwrap_or(false);
    let mode = if webhook_url.is_some() {
        "webhook"
    } else if cli_command.is_some() {
        "cli"
    } else {
        "manual"
    };

    BridgeConfig {
        mode: mode.to_string(),
        webhook_url,
        cli_command,
        telegram_enabled,
    }
}
