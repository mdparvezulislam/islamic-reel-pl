use crate::security;
use anyhow::{bail, Context, Result};
use chrono::Utc;
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};

/// Canonical ordered stage list matching `migrations/0001_initial.sql` and `job.schema.json`.
pub const PIPELINE_STAGES: [&str; 10] = [
    "ocr",
    "dedupe",
    "script",
    "approval",
    "voice",
    "align",
    "render",
    "qa",
    "bundle",
    "publish",
];

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PipelineJobRecord {
    pub job_id: String,
    pub hadith_id: String,
    pub stage: String,
    pub status: String,
    pub stage_hash: String,
    pub upstream_hashes: BTreeMap<String, String>,
    pub artifact_path: Option<String>,
    pub artifact_sha256: Option<String>,
    pub resumable_checkpoint: String,
    pub eta_seconds: i64,
    pub peak_ram_mb: f64,
    pub error_message_redacted: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

/// Computes deterministic content-addressed stage hash:
/// SHA-256(upstream_hashes + stage_config + schema_version + code_version).
/// Changing only voice config invalidates voice -> align -> render, never OCR or script.
#[allow(dead_code)]
pub fn compute_stage_hash(
    upstream_hashes: &BTreeMap<String, String>,
    stage_config_json: &str,
    schema_version: &str,
    code_version: &str,
) -> String {
    let mut hasher = Sha256::new();
    for (k, v) in upstream_hashes {
        hasher.update(k.as_bytes());
        hasher.update(b"=");
        hasher.update(v.as_bytes());
        hasher.update(b"\n");
    }
    hasher.update(stage_config_json.as_bytes());
    hasher.update(b"|schema:");
    hasher.update(schema_version.as_bytes());
    hasher.update(b"|code:");
    hasher.update(code_version.as_bytes());
    hex::encode(hasher.finalize())
}

/// Computes idempotent publish key preventing duplicate posts across retries/crashes:
/// SHA-256(hadith_id + angle_hash + platform_set + format_profile).
#[allow(dead_code)]
pub fn compute_idempotency_key(
    hadith_id: &str,
    angle_hash: &str,
    platform_set: &str,
    format_profile: &str,
) -> String {
    let mut hasher = Sha256::new();
    hasher.update(hadith_id.as_bytes());
    hasher.update(b"|");
    hasher.update(angle_hash.as_bytes());
    hasher.update(b"|");
    hasher.update(platform_set.as_bytes());
    hasher.update(b"|");
    hasher.update(format_profile.as_bytes());
    hex::encode(hasher.finalize())
}

pub fn is_valid_stage(stage: &str) -> bool {
    PIPELINE_STAGES.contains(&stage)
}

/// Returns the exact ordered list of downstream stages invalidated when `stage` changes.
/// For example, `"voice"` -> `["voice", "align", "render", "qa", "bundle", "publish"]`
/// (never `"ocr"` or `"script"`).
pub fn invalidate_from_stage(stage: &str) -> Result<Vec<&'static str>> {
    let Some(idx) = PIPELINE_STAGES.iter().position(|s| *s == stage) else {
        bail!("Unknown pipeline stage: '{stage}'");
    };
    Ok(PIPELINE_STAGES[idx..].to_vec())
}

/// Computes the content-addressed artifact path inside `<data_dir>/artifacts/<stage>/<stage_hash>.<ext>`.
/// Validates stage, hash characters, and extension to prevent path traversal.
#[allow(dead_code)]
pub fn artifact_path_for(
    data_dir: &Path,
    stage: &str,
    stage_hash: &str,
    ext: &str,
) -> Result<PathBuf> {
    if !is_valid_stage(stage) {
        bail!("Invalid pipeline stage for artifact path: '{stage}'");
    }
    let clean_hash = stage_hash.trim().to_ascii_lowercase();
    if clean_hash.is_empty()
        || !clean_hash
            .chars()
            .all(|c| c.is_ascii_hexdigit())
    {
        bail!("Invalid stage_hash for artifact path: must be non-empty hex");
    }
    let clean_ext = ext.trim().trim_start_matches('.');
    if clean_ext.is_empty()
        || !clean_ext
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-')
    {
        bail!("Invalid artifact extension: '{ext}'");
    }
    Ok(data_dir
        .join("artifacts")
        .join(stage)
        .join(format!("{clean_hash}.{clean_ext}")))
}

#[allow(dead_code)]
pub fn file_sha256(path: &Path) -> Result<String> {
    let bytes = fs::read(path)
        .with_context(|| format!("Failed reading artifact at {}", path.display()))?;
    let mut hasher = Sha256::new();
    hasher.update(&bytes);
    Ok(hex::encode(hasher.finalize()))
}

/// Checks whether a pipeline stage can be skipped due to a verified content-addressed cache hit:
/// - `pipeline_jobs` contains a row matching `stage_hash` with status `COMPLETED` or `SKIPPED_CACHE_HIT`
/// - `artifact_path` exists on disk as a non-empty file
/// - If `artifact_sha256` is recorded in SQLite, its live file SHA-256 matches exactly.
#[allow(dead_code)]
pub fn should_skip_stage(conn: &Connection, stage_hash: &str, artifact_path: &Path) -> Result<bool> {
    if !artifact_path.is_file() {
        return Ok(false);
    }
    let meta = fs::metadata(artifact_path)?;
    if meta.len() == 0 {
        return Ok(false);
    }

    let row: Option<(String, Option<String>)> = conn
        .query_row(
            "SELECT status, artifact_sha256
             FROM pipeline_jobs
             WHERE stage_hash = ?1 AND status IN ('COMPLETED', 'SKIPPED_CACHE_HIT')
             ORDER BY updated_at DESC
             LIMIT 1",
            params![stage_hash],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .optional()?;

    let Some((_status, expected_sha)) = row else {
        return Ok(false);
    };

    if let Some(expected) = expected_sha.filter(|s| !s.trim().is_empty()) {
        let actual = file_sha256(artifact_path)?;
        return Ok(actual.eq_ignore_ascii_case(&expected));
    }

    Ok(true)
}

/// Inserts or updates a stage row inside SQLite `pipeline_jobs`.
#[allow(dead_code)]
pub fn upsert_pipeline_job(conn: &Connection, record: &PipelineJobRecord) -> Result<()> {
    if !is_valid_stage(&record.stage) {
        bail!("Invalid pipeline stage: {}", record.stage);
    }
    if !matches!(
        record.status.as_str(),
        "PENDING" | "RUNNING" | "SKIPPED_CACHE_HIT" | "COMPLETED" | "FAILED" | "CANCELLED"
    ) {
        bail!("Invalid pipeline status: {}", record.status);
    }

    let upstream_json = serde_json::to_string(&record.upstream_hashes)?;
    let redacted_error = record
        .error_message_redacted
        .as_deref()
        .map(security::redact_secrets);
    let now = Utc::now().to_rfc3339();
    let created_at = if record.created_at.trim().is_empty() {
        now.as_str()
    } else {
        record.created_at.as_str()
    };
    let updated_at = if record.updated_at.trim().is_empty() {
        now.as_str()
    } else {
        record.updated_at.as_str()
    };

    conn.execute(
        "INSERT INTO pipeline_jobs (
            job_id, hadith_id, stage, status, stage_hash, upstream_hashes_json,
            artifact_path, artifact_sha256, resumable_checkpoint, eta_seconds,
            peak_ram_mb, error_message_redacted, created_at, updated_at
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14)
        ON CONFLICT(job_id, stage) DO UPDATE SET
            hadith_id = excluded.hadith_id,
            status = excluded.status,
            stage_hash = excluded.stage_hash,
            upstream_hashes_json = excluded.upstream_hashes_json,
            artifact_path = excluded.artifact_path,
            artifact_sha256 = excluded.artifact_sha256,
            resumable_checkpoint = excluded.resumable_checkpoint,
            eta_seconds = excluded.eta_seconds,
            peak_ram_mb = excluded.peak_ram_mb,
            error_message_redacted = excluded.error_message_redacted,
            updated_at = excluded.updated_at",
        params![
            record.job_id,
            record.hadith_id,
            record.stage,
            record.status,
            record.stage_hash,
            upstream_json,
            record.artifact_path,
            record.artifact_sha256,
            record.resumable_checkpoint,
            record.eta_seconds,
            record.peak_ram_mb,
            redacted_error,
            created_at,
            updated_at,
        ],
    )?;
    Ok(())
}

#[allow(dead_code)]
pub fn get_pipeline_job(
    conn: &Connection,
    job_id: &str,
    stage: &str,
) -> Result<Option<PipelineJobRecord>> {
    let mut stmt = conn.prepare(
        "SELECT job_id, hadith_id, stage, status, stage_hash, upstream_hashes_json,
                artifact_path, artifact_sha256, resumable_checkpoint, eta_seconds,
                peak_ram_mb, error_message_redacted, created_at, updated_at
         FROM pipeline_jobs
         WHERE job_id = ?1 AND stage = ?2",
    )?;
    let row = stmt
        .query_row(params![job_id, stage], |r| {
            let upstream_json: String = r.get(5)?;
            Ok(PipelineJobRecord {
                job_id: r.get(0)?,
                hadith_id: r.get(1)?,
                stage: r.get(2)?,
                status: r.get(3)?,
                stage_hash: r.get(4)?,
                upstream_hashes: serde_json::from_str(&upstream_json).unwrap_or_default(),
                artifact_path: r.get(6)?,
                artifact_sha256: r.get(7)?,
                resumable_checkpoint: r.get(8)?,
                eta_seconds: r.get(9)?,
                peak_ram_mb: r.get(10)?,
                error_message_redacted: r.get(11)?,
                created_at: r.get(12)?,
                updated_at: r.get(13)?,
            })
        })
        .optional()?;
    Ok(row)
}

#[allow(dead_code)]
pub fn list_pipeline_jobs(conn: &Connection, job_id: &str) -> Result<Vec<PipelineJobRecord>> {
    let mut stmt = conn.prepare(
        "SELECT job_id, hadith_id, stage, status, stage_hash, upstream_hashes_json,
                artifact_path, artifact_sha256, resumable_checkpoint, eta_seconds,
                peak_ram_mb, error_message_redacted, created_at, updated_at
         FROM pipeline_jobs
         WHERE job_id = ?1",
    )?;
    let rows = stmt.query_map(params![job_id], |r| {
        let upstream_json: String = r.get(5)?;
        Ok(PipelineJobRecord {
            job_id: r.get(0)?,
            hadith_id: r.get(1)?,
            stage: r.get(2)?,
            status: r.get(3)?,
            stage_hash: r.get(4)?,
            upstream_hashes: serde_json::from_str(&upstream_json).unwrap_or_default(),
            artifact_path: r.get(6)?,
            artifact_sha256: r.get(7)?,
            resumable_checkpoint: r.get(8)?,
            eta_seconds: r.get(9)?,
            peak_ram_mb: r.get(10)?,
            error_message_redacted: r.get(11)?,
            created_at: r.get(12)?,
            updated_at: r.get(13)?,
        })
    })?;
    let mut out = Vec::new();
    for r in rows {
        out.push(r?);
    }
    out.sort_by_key(|j| {
        PIPELINE_STAGES
            .iter()
            .position(|s| *s == j.stage)
            .unwrap_or(usize::MAX)
    });
    Ok(out)
}

/// Resets `stage` and all its downstream stages for `job_id` back to `PENDING`,
/// leaving upstream stages (e.g., `ocr`, `dedupe`, `script`, `approval`) intact.
#[allow(dead_code)]
pub fn invalidate_job_stages_in_db(
    conn: &Connection,
    job_id: &str,
    from_stage: &str,
) -> Result<Vec<&'static str>> {
    let stages = invalidate_from_stage(from_stage)?;
    let now = Utc::now().to_rfc3339();
    for stage in &stages {
        conn.execute(
            "UPDATE pipeline_jobs
             SET status = 'PENDING',
                 artifact_path = NULL,
                 artifact_sha256 = NULL,
                 error_message_redacted = NULL,
                 updated_at = ?1
             WHERE job_id = ?2 AND stage = ?3",
            params![now, job_id, *stage],
        )?;
    }
    Ok(stages)
}
