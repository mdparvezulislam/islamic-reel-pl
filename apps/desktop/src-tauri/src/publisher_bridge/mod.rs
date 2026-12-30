use crate::db::models::PublishBundle;
use crate::security;
use anyhow::{bail, Context, Result};
use chrono::Utc;
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};

/// Publisher Bridge connecting `vault/outbox/<job_id>/` bundles to the user's
/// existing local social media auto-publisher via HTTP Webhook or CLI command.
#[derive(Debug, Clone, Serialize)]
pub struct BridgeConfig {
    pub mode: String,
    pub webhook_url: Option<String>,
    pub cli_command: Option<String>,
    pub telegram_enabled: bool,
}

pub fn current_bridge_config() -> BridgeConfig {
    let webhook_url = std::env::var("PUBLISHER_WEBHOOK_URL")
        .ok()
        .filter(|s| !s.is_empty());
    let cli_command = std::env::var("PUBLISHER_CLI_CMD")
        .ok()
        .filter(|s| !s.is_empty());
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

fn validate_job_id_segment(job_id: &str) -> Result<&str> {
    let trimmed = job_id.trim();
    if trimmed.is_empty()
        || trimmed.contains("..")
        || trimmed.contains('/')
        || trimmed.contains('\\')
        || !trimmed
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_' || c == '.')
    {
        bail!("Invalid job_id segment for outbox path: '{job_id}'");
    }
    Ok(trimmed)
}

/// Writes an idempotent outbox bundle manifest to `vault/outbox/<job_id>/publish_meta.json`.
#[allow(dead_code)]
pub fn write_outbox_bundle(data_dir: &Path, bundle: &PublishBundle) -> Result<PathBuf> {
    let job_id = validate_job_id_segment(&bundle.job_id)?;
    if bundle.idempotency_key.trim().is_empty() {
        bail!("PublishBundle idempotency_key must not be empty");
    }
    if bundle.pinned_comment.grade_source.trim().is_empty() {
        bail!("PublishBundle pinned_comment.grade_source is mandatory");
    }

    let outbox_dir = data_dir.join("vault").join("outbox").join(job_id);
    fs::create_dir_all(&outbox_dir)
        .with_context(|| format!("Failed creating outbox dir {}", outbox_dir.display()))?;

    let mut sanitized = bundle.clone();
    sanitized.bridge.last_error = sanitized
        .bridge
        .last_error
        .as_deref()
        .map(security::redact_secrets);

    let meta_path = outbox_dir.join("publish_meta.json");
    let json = serde_json::to_string_pretty(&sanitized)?;
    fs::write(&meta_path, json)
        .with_context(|| format!("Failed writing {}", meta_path.display()))?;
    Ok(meta_path)
}

// ---------------------------------------------------------------------------
// SQLite `publish_attempts` Idempotency Lock
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PublishAttemptRecord {
    pub idempotency_key: String,
    pub job_id: String,
    pub platform: String,
    pub status: String,
    pub attempt_count: i64,
    pub last_error_redacted: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "outcome", rename_all = "snake_case")]
pub enum PublishClaimResult {
    Claimed {
        attempt_count: i64,
    },
    RetryAllowed {
        attempt_count: i64,
    },
    DuplicateBlocked {
        existing_status: String,
        attempt_count: i64,
    },
}

/// Atomically claims a `publish_attempts` row by `idempotency_key`.
/// Guarantees retries NEVER double-post any key already in `PENDING`, `DISPATCHED`, or `CONFIRMED`.
/// A key explicitly marked `FAILED` transitions back to `PENDING` with incremented `attempt_count`.
pub fn claim_publish_attempt(
    conn: &Connection,
    idempotency_key: &str,
    job_id: &str,
    platform: &str,
) -> Result<PublishClaimResult> {
    let key = idempotency_key.trim();
    if key.is_empty() {
        bail!("idempotency_key must not be empty");
    }
    if job_id.trim().is_empty() || platform.trim().is_empty() {
        bail!("job_id and platform must not be empty");
    }

    let now = Utc::now().to_rfc3339();
    let tx = conn.unchecked_transaction()?;

    let existing: Option<(String, i64)> = tx
        .query_row(
            "SELECT status, attempt_count FROM publish_attempts WHERE idempotency_key = ?1",
            params![key],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .optional()?;

    let outcome = match existing {
        None => {
            tx.execute(
                "INSERT INTO publish_attempts (
                    idempotency_key, job_id, platform, status, attempt_count,
                    last_error_redacted, created_at, updated_at
                ) VALUES (?1, ?2, ?3, 'PENDING', 1, NULL, ?4, ?4)",
                params![key, job_id.trim(), platform.trim(), now],
            )?;
            PublishClaimResult::Claimed { attempt_count: 1 }
        }
        Some((status, count)) if status == "FAILED" => {
            let next_count = count + 1;
            tx.execute(
                "UPDATE publish_attempts
                 SET status = 'PENDING', attempt_count = ?1, updated_at = ?2
                 WHERE idempotency_key = ?3",
                params![next_count, now, key],
            )?;
            PublishClaimResult::RetryAllowed {
                attempt_count: next_count,
            }
        }
        Some((status, count)) => PublishClaimResult::DuplicateBlocked {
            existing_status: status,
            attempt_count: count,
        },
    };

    tx.commit()?;
    Ok(outcome)
}

#[allow(dead_code)]
pub fn mark_publish_status(
    conn: &Connection,
    idempotency_key: &str,
    status: &str,
    error: Option<&str>,
) -> Result<bool> {
    if !matches!(status, "PENDING" | "DISPATCHED" | "CONFIRMED" | "FAILED") {
        bail!("Invalid publish_attempts status: '{status}'");
    }
    let redacted = error.map(security::redact_secrets);
    let now = Utc::now().to_rfc3339();
    let updated = conn.execute(
        "UPDATE publish_attempts
         SET status = ?1, last_error_redacted = ?2, updated_at = ?3
         WHERE idempotency_key = ?4",
        params![status, redacted, now, idempotency_key.trim()],
    )?;
    Ok(updated > 0)
}

#[allow(dead_code)]
pub fn get_publish_attempt(
    conn: &Connection,
    idempotency_key: &str,
) -> Result<Option<PublishAttemptRecord>> {
    let mut stmt = conn.prepare(
        "SELECT idempotency_key, job_id, platform, status, attempt_count,
                last_error_redacted, created_at, updated_at
         FROM publish_attempts
         WHERE idempotency_key = ?1",
    )?;
    let row = stmt
        .query_row(params![idempotency_key.trim()], |r| {
            Ok(PublishAttemptRecord {
                idempotency_key: r.get(0)?,
                job_id: r.get(1)?,
                platform: r.get(2)?,
                status: r.get(3)?,
                attempt_count: r.get(4)?,
                last_error_redacted: r.get(5)?,
                created_at: r.get(6)?,
                updated_at: r.get(7)?,
            })
        })
        .optional()?;
    Ok(row)
}

// ---------------------------------------------------------------------------
// Telegram Mobile Approval Payload Builder (no bot token embedded)
// ---------------------------------------------------------------------------

#[allow(dead_code)]
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TelegramInlineButton {
    pub text: String,
    pub callback_data: String,
}

#[allow(dead_code)]
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TelegramApprovalPayload {
    pub chat_id: String,
    pub job_id: String,
    pub hadith_id: String,
    pub qa_thumb_path: String,
    pub caption_text: String,
    pub grade_badge: String,
    pub inline_keyboard: Vec<Vec<TelegramInlineButton>>,
}

/// Builds a Telegram `sendPhoto` approval payload carrying the original Hadith,
/// mandatory `grade_source` badge, script preview, and `qa_thumb.webp` path.
#[allow(dead_code, clippy::too_many_arguments)]
pub fn build_telegram_approval_payload(
    chat_id: &str,
    job_id: &str,
    hadith_id: &str,
    reference_bn: &str,
    grade: &str,
    grade_source: &str,
    arabic_text: &str,
    bangla_translation: &str,
    script_text: &str,
    qa_thumb_path: &str,
) -> Result<TelegramApprovalPayload> {
    if grade.trim().is_empty() || grade_source.trim().is_empty() {
        bail!("Telegram approval payload requires both grade and grade_source");
    }
    if qa_thumb_path.trim().is_empty() {
        bail!("Telegram approval payload requires qa_thumb.webp path");
    }

    let grade_badge = format!("{} ({})", grade.trim(), grade_source.trim());
    let caption_text = format!(
        "Hadith Approval Request\nJob: {job_id}\nReference: {reference_bn}\nGrade: {grade_badge}\n\nArabic:\n{arabic_text}\n\nTranslation:\n{bangla_translation}\n\nScript:\n{script_text}"
    );

    Ok(TelegramApprovalPayload {
        chat_id: chat_id.trim().to_string(),
        job_id: job_id.trim().to_string(),
        hadith_id: hadith_id.trim().to_string(),
        qa_thumb_path: qa_thumb_path.trim().to_string(),
        caption_text,
        grade_badge,
        inline_keyboard: vec![vec![
            TelegramInlineButton {
                text: "Approve".to_string(),
                callback_data: format!("approve:{job_id}"),
            },
            TelegramInlineButton {
                text: "Needs Revision".to_string(),
                callback_data: format!("revise:{job_id}"),
            },
            TelegramInlineButton {
                text: "Reject".to_string(),
                callback_data: format!("reject:{job_id}"),
            },
        ]],
    })
}
