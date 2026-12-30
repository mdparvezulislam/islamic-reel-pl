pub mod generated_manifest;
pub mod models;

use crate::dedupe::{normalized_sha256, simhash_hex};
use anyhow::{bail, Context, Result};
use chrono::Utc;
use models::{
    ApprovalRecord, HadithInsert, HadithRecord, HadithVerificationStatus, LexiconEntry,
    LexiconEntryInput, QaReportRecord,
};
use rusqlite::{params, Connection, OptionalExtension, Row};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

pub const APP_BUNDLE_ID: &str = "com.projuktilabs.islamic-reel-pl";
pub const INITIAL_MIGRATION_SQL: &str = include_str!("../../migrations/0001_initial.sql");
pub const MIGRATION_0002_SQL: &str = include_str!("../../migrations/0002_edition_and_references.sql");

/// macOS convention: ~/Library/Application Support/com.projuktilabs.islamic-reel-pl/
/// Overridable via ISLAMIC_REEL_DATA_DIR (or legacy HADITH_DATA_DIR).
pub fn default_data_dir() -> PathBuf {
    for var in ["ISLAMIC_REEL_DATA_DIR", "HADITH_DATA_DIR"] {
        if let Ok(custom) = std::env::var(var) {
            if !custom.trim().is_empty() {
                return PathBuf::from(custom);
            }
        }
    }
    let home = dirs::home_dir().unwrap_or_else(|| PathBuf::from("."));
    home.join("Library")
        .join("Application Support")
        .join(APP_BUNDLE_ID)
}

/// macOS convention: ~/Library/Caches/com.projuktilabs.islamic-reel-pl/
/// Programmatically excluded from Time Machine backups.
pub fn default_cache_dir() -> PathBuf {
    let home = dirs::home_dir().unwrap_or_else(|| PathBuf::from("."));
    home.join("Library").join("Caches").join(APP_BUNDLE_ID)
}

pub fn exclude_from_time_machine(path: &Path) {
    #[cfg(target_os = "macos")]
    {
        let _ = Command::new("tmutil")
            .args(["addexclusion", &path.to_string_lossy()])
            .output();
    }
    #[cfg(not(target_os = "macos"))]
    {
        let _ = path;
    }
}

pub fn ensure_storage_dirs(data_dir: &Path, cache_dir: &Path) -> Result<()> {
    for rel in [
        "vault/books_pdf",
        "vault/projects",
        "vault/exports",
        "vault/outbox",
        "vault/approvals", // Permanent compact qa_thumb.webp proofs
        "vault/backups",   // SQLite online backups
        "vault/logs",      // launchd & daemon logs
        "artifacts",       // Content-addressed resumable stage artifacts
        "library/models",
        "library/hdri",
        "library/glb",
        "library/ambience",
    ] {
        fs::create_dir_all(data_dir.join(rel))
            .with_context(|| format!("Failed creating data dir: {rel}"))?;
    }

    for rel in ["previews", "qa_sheets_full", "voice_drafts", "tmp_ocr"] {
        fs::create_dir_all(cache_dir.join(rel))
            .with_context(|| format!("Failed creating cache dir: {rel}"))?;
    }

    exclude_from_time_machine(cache_dir);
    Ok(())
}

pub fn open_connection(db_path: &Path) -> Result<Connection> {
    let conn = Connection::open(db_path)
        .with_context(|| format!("Failed opening SQLite DB at {}", db_path.display()))?;
    conn.execute_batch("PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;")?;
    Ok(conn)
}

pub fn init_database(data_dir: &Path, cache_dir: &Path) -> Result<PathBuf> {
    ensure_storage_dirs(data_dir, cache_dir)?;
    let db_path = data_dir.join("vault").join("hadith_studio.db");
    let conn = open_connection(&db_path)?;
    conn.execute_batch(INITIAL_MIGRATION_SQL)
        .context("Failed executing 0001_initial.sql migration")?;
    // Idempotently apply 0002 only if `hadiths.edition_id` doesn't exist yet
    let has_edition_id: bool = conn
        .query_row(
            "SELECT COUNT(*) > 0 FROM pragma_table_info('hadiths') WHERE name = 'edition_id'",
            [],
            |r| r.get(0),
        )
        .unwrap_or(false);
    if !has_edition_id {
        conn.execute_batch(MIGRATION_0002_SQL)
            .context("Failed executing 0002_edition_and_references.sql migration")?;
    }
    conn.execute(
        "INSERT OR REPLACE INTO db_meta (key, value, updated_at) VALUES ('migration_version', '2', datetime('now'))",
        [],
    )?;
    conn.execute(
        "INSERT OR REPLACE INTO db_meta (key, value, updated_at) VALUES ('vector_backend', 'rust_in_process_cosine_f32', datetime('now'))",
        [],
    )?;
    Ok(db_path)
}

/// Runs periodic WAL checkpoint to keep WAL files compact on M1 SSD.
#[allow(dead_code)]
pub fn wal_checkpoint_truncate(db_path: &Path) -> Result<()> {
    let conn = open_connection(db_path)?;
    conn.execute_batch("PRAGMA wal_checkpoint(TRUNCATE);")?;
    Ok(())
}

/// Online SQLite backup via VACUUM INTO + PRAGMA integrity_check verification.
pub fn backup_and_verify(db_path: &Path, backup_dest: &Path) -> Result<bool> {
    if let Some(parent) = backup_dest.parent() {
        fs::create_dir_all(parent)?;
    }
    if backup_dest.exists() {
        fs::remove_file(backup_dest)?;
    }
    let conn = open_connection(db_path)?;
    conn.execute_batch("PRAGMA wal_checkpoint(TRUNCATE);")?;
    let escaped = backup_dest.to_string_lossy().replace('\'', "''");
    conn.execute_batch(&format!("VACUUM INTO '{escaped}';"))?;

    let verify_conn = open_connection(backup_dest)?;
    let result: String = verify_conn.query_row("PRAGMA integrity_check;", [], |r| r.get(0))?;
    Ok(result.eq_ignore_ascii_case("ok"))
}

// ---------------------------------------------------------------------------
// Hadiths CRUD (enforces UNIQUE(book_slug, hadith_number) & required grade_source)
// ---------------------------------------------------------------------------

fn row_to_hadith(row: &Row<'_>) -> rusqlite::Result<HadithRecord> {
    let hijri_json: String = row.get("hijri_tags_json")?;
    let topic_json: String = row.get("topic_tags_json")?;
    let status_str: String = row.get("verification_status")?;
    let status = HadithVerificationStatus::from_db(&status_str).unwrap_or(HadithVerificationStatus::RAW);

    Ok(HadithRecord {
        schema_version: "1.0.0".to_string(),
        id: row.get("id")?,
        edition_id: row.get("edition_id")?,
        book_slug: row.get("book_slug")?,
        book_name_bn: row.get("book_name_bn")?,
        book_name_en: row.get("book_name_en")?,
        edition: row.get("edition")?,
        chapter_bn: row.get("chapter_bn")?,
        hadith_number: row.get("hadith_number")?,
        narrator_bn: row.get("narrator_bn")?,
        grade: row.get("grade")?,
        grade_source: row.get("grade_source")?,
        arabic_text: row.get("arabic_text")?,
        bangla_translation: row.get("bangla_translation")?,
        source_pdf_file: row.get("source_pdf_file")?,
        source_pdf_page: row.get("source_pdf_page")?,
        printed_page: row.get("printed_page")?,
        bbox_json: row.get("bbox_json")?,
        sha256_hash: row.get("sha256_hash")?,
        simhash_hex: row.get("simhash_hex")?,
        hijri_tags: serde_json::from_str(&hijri_json).unwrap_or_default(),
        topic_tags: serde_json::from_str(&topic_json).unwrap_or_default(),
        verification_status: status,
        duplicate_of_id: row.get("duplicate_of_id")?,
        similarity_score: row.get("similarity_score")?,
        approved_by: row.get("approved_by")?,
        approved_at: row.get("approved_at")?,
        created_at: row.get("created_at")?,
        updated_at: row.get("updated_at")?,
    })
}

pub fn insert_hadith(conn: &Connection, input: &HadithInsert) -> Result<HadithRecord> {
    if input.id.trim().is_empty() {
        bail!("Hadith id must not be empty");
    }
    if input.book_slug.trim().is_empty() {
        bail!("book_slug must not be empty");
    }
    if input.hadith_number.trim().is_empty() {
        bail!("hadith_number must not be empty");
    }
    if input.grade.trim().is_empty() {
        bail!("grade must not be empty");
    }
    if input.grade_source.trim().is_empty() {
        bail!("grade_source is mandatory and must not be empty (e.g., ইমাম বুখারী, শাইখ আল-আলবানী)");
    }
    if input.arabic_text.trim().is_empty() || input.bangla_translation.trim().is_empty() {
        bail!("arabic_text and bangla_translation must not be empty");
    }
    if input.source_pdf_page < 1 {
        bail!("source_pdf_page must be >= 1");
    }

    let combined = format!("{} {}", input.arabic_text, input.bangla_translation);
    let sha256_hash = input
        .sha256_hash
        .clone()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| normalized_sha256(&combined));
    let simhash = input
        .simhash_hex
        .clone()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| simhash_hex(&combined));
    let edition_id = input
        .edition_id
        .clone()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| format!("{}:{}", input.book_slug.trim(), input.edition.trim()));
    let status = input
        .verification_status
        .clone()
        .unwrap_or(HadithVerificationStatus::RAW);
    let now = Utc::now().to_rfc3339();
    let hijri_json = serde_json::to_string(&input.hijri_tags)?;
    let topic_json = serde_json::to_string(&input.topic_tags)?;

    conn.execute(
        "INSERT INTO hadiths (
            id, edition_id, book_slug, book_name_bn, book_name_en, edition, chapter_bn,
            hadith_number, narrator_bn, grade, grade_source, arabic_text,
            bangla_translation, source_pdf_file, source_pdf_page, printed_page, bbox_json,
            sha256_hash, simhash_hex, hijri_tags_json, topic_tags_json, verification_status,
            created_at, updated_at
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?16, ?17, ?18, ?19, ?20, ?21, ?22, ?23, ?23)",
        params![
            input.id.trim(),
            edition_id,
            input.book_slug.trim(),
            input.book_name_bn.trim(),
            input.book_name_en.as_deref(),
            input.edition.trim(),
            input.chapter_bn.trim(),
            input.hadith_number.trim(),
            input.narrator_bn.trim(),
            input.grade.trim(),
            input.grade_source.trim(),
            input.arabic_text,
            input.bangla_translation,
            input.source_pdf_file.trim(),
            input.source_pdf_page,
            input.printed_page.as_deref(),
            input.bbox_json.as_deref(),
            sha256_hash,
            simhash,
            hijri_json,
            topic_json,
            status.as_str(),
            now,
        ],
    )
    .with_context(|| {
        format!(
            "Failed inserting hadith {}:{}",
            edition_id, input.hadith_number
        )
    })?;

    get_hadith_by_id(conn, input.id.trim())?.context("Inserted hadith could not be reloaded")
}

pub fn get_hadith_by_id(conn: &Connection, id: &str) -> Result<Option<HadithRecord>> {
    let mut stmt = conn.prepare("SELECT * FROM hadiths WHERE id = ?1")?;
    let record = stmt.query_row(params![id], row_to_hadith).optional()?;
    Ok(record)
}

pub fn list_hadiths(
    conn: &Connection,
    status_filter: Option<&str>,
    limit: Option<i64>,
    offset: Option<i64>,
) -> Result<Vec<HadithRecord>> {
    let lim = limit.unwrap_or(100).clamp(1, 500);
    let off = offset.unwrap_or(0).max(0);

    let mut out = Vec::new();
    if let Some(status) = status_filter.filter(|s| !s.trim().is_empty()) {
        if HadithVerificationStatus::from_db(status).is_none() {
            bail!("Invalid verification_status filter: {status}");
        }
        let mut stmt = conn.prepare(
            "SELECT * FROM hadiths WHERE verification_status = ?1 ORDER BY updated_at DESC LIMIT ?2 OFFSET ?3",
        )?;
        let rows = stmt.query_map(params![status, lim, off], row_to_hadith)?;
        for row in rows {
            out.push(row?);
        }
    } else {
        let mut stmt = conn.prepare(
            "SELECT * FROM hadiths ORDER BY updated_at DESC LIMIT ?1 OFFSET ?2",
        )?;
        let rows = stmt.query_map(params![lim, off], row_to_hadith)?;
        for row in rows {
            out.push(row?);
        }
    }
    Ok(out)
}

#[allow(dead_code)]
pub fn update_hadith_status(
    conn: &Connection,
    id: &str,
    status: HadithVerificationStatus,
    approved_by: Option<&str>,
) -> Result<bool> {
    let now = Utc::now().to_rfc3339();
    let approved_at = match status {
        HadithVerificationStatus::VERIFIED | HadithVerificationStatus::LOCKED => {
            approved_by.map(|_| now.clone())
        }
        HadithVerificationStatus::RAW => None,
    };
    let changed = conn.execute(
        "UPDATE hadiths
         SET verification_status = ?1,
             approved_by = COALESCE(?2, approved_by),
             approved_at = COALESCE(?3, approved_at),
             updated_at = ?4
         WHERE id = ?5",
        params![status.as_str(), approved_by, approved_at, now, id],
    )?;
    Ok(changed > 0)
}

// ---------------------------------------------------------------------------
// Pronunciation Lexicon CRUD
// ---------------------------------------------------------------------------

pub fn list_lexicon(conn: &Connection) -> Result<Vec<LexiconEntry>> {
    let mut stmt = conn.prepare(
        "SELECT id, source, spoken_bn, category, pause_after_ms
         FROM pronunciation_lexicon
         ORDER BY category ASC, source ASC",
    )?;
    let rows = stmt.query_map([], |row| {
        Ok(LexiconEntry {
            id: row.get(0)?,
            source: row.get(1)?,
            spoken_bn: row.get(2)?,
            category: row.get(3)?,
            pause_after_ms: row.get(4)?,
        })
    })?;
    let mut out = Vec::new();
    for r in rows {
        out.push(r?);
    }
    Ok(out)
}



pub fn upsert_lexicon_entry(conn: &Connection, entry: &LexiconEntryInput) -> Result<LexiconEntry> {
    let source = entry.source.trim();
    let spoken_bn = entry.spoken_bn.trim();
    if source.is_empty() || spoken_bn.is_empty() {
        bail!("Lexicon source and spoken_bn must not be empty");
    }
    if entry.pause_after_ms < 0 {
        bail!("pause_after_ms must be >= 0");
    }
    let category = if entry.category.trim().is_empty() {
        "custom"
    } else {
        entry.category.trim()
    };

    conn.execute(
        "INSERT INTO pronunciation_lexicon (source, spoken_bn, category, pause_after_ms)
         VALUES (?1, ?2, ?3, ?4)
         ON CONFLICT(source) DO UPDATE SET
            spoken_bn = excluded.spoken_bn,
            category = excluded.category,
            pause_after_ms = excluded.pause_after_ms",
        params![source, spoken_bn, category, entry.pause_after_ms],
    )?;

    let saved = conn.query_row(
        "SELECT id, source, spoken_bn, category, pause_after_ms
         FROM pronunciation_lexicon WHERE source = ?1",
        params![source],
        |row| {
            Ok(LexiconEntry {
                id: row.get(0)?,
                source: row.get(1)?,
                spoken_bn: row.get(2)?,
                category: row.get(3)?,
                pause_after_ms: row.get(4)?,
            })
        },
    )?;
    Ok(saved)
}

// ---------------------------------------------------------------------------
// Approvals CRUD
// ---------------------------------------------------------------------------

#[allow(dead_code)]
pub fn insert_approval(conn: &Connection, record: &ApprovalRecord) -> Result<()> {
    if !matches!(
        record.channel.as_str(),
        "desktop_split_view" | "telegram_mobile"
    ) {
        bail!("Invalid approval channel: {}", record.channel);
    }
    if !matches!(
        record.decision.as_str(),
        "APPROVED" | "REJECTED" | "NEEDS_REVISION"
    ) {
        bail!("Invalid approval decision: {}", record.decision);
    }
    if record.qa_thumb_vault_path.trim().is_empty() {
        bail!("qa_thumb_vault_path is required as permanent proof");
    }

    conn.execute(
        "INSERT INTO approvals (
            approval_id, job_id, hadith_id, channel, decision, approver_id,
            hadith_snapshot_sha256, script_snapshot_sha256, qa_thumb_vault_path,
            note, decided_at
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11)",
        params![
            record.approval_id,
            record.job_id,
            record.hadith_id,
            record.channel,
            record.decision,
            record.approver_id,
            record.hadith_snapshot_sha256,
            record.script_snapshot_sha256,
            record.qa_thumb_vault_path,
            record.note,
            record.decided_at,
        ],
    )?;
    Ok(())
}

#[allow(dead_code)]
pub fn list_approvals_for_job(conn: &Connection, job_id: &str) -> Result<Vec<ApprovalRecord>> {
    let mut stmt = conn.prepare(
        "SELECT approval_id, job_id, hadith_id, channel, decision, approver_id,
                hadith_snapshot_sha256, script_snapshot_sha256, qa_thumb_vault_path,
                note, decided_at
         FROM approvals
         WHERE job_id = ?1
         ORDER BY decided_at DESC",
    )?;
    let rows = stmt.query_map(params![job_id], |row| {
        Ok(ApprovalRecord {
            schema_version: "1.0.0".to_string(),
            approval_id: row.get(0)?,
            job_id: row.get(1)?,
            hadith_id: row.get(2)?,
            channel: row.get(3)?,
            decision: row.get(4)?,
            approver_id: row.get(5)?,
            hadith_snapshot_sha256: row.get(6)?,
            script_snapshot_sha256: row.get(7)?,
            qa_thumb_vault_path: row.get(8)?,
            note: row.get(9)?,
            decided_at: row.get(10)?,
        })
    })?;
    let mut out = Vec::new();
    for r in rows {
        out.push(r?);
    }
    Ok(out)
}



// ---------------------------------------------------------------------------
// QA Reports CRUD
// ---------------------------------------------------------------------------

#[allow(dead_code)]
pub fn insert_qa_report(conn: &Connection, report: &QaReportRecord) -> Result<()> {
    conn.execute(
        "INSERT INTO qa_reports (report_id, job_id, passed, report_json, created_at)
         VALUES (?1, ?2, ?3, ?4, ?5)",
        params![
            report.report_id,
            report.job_id,
            if report.passed { 1 } else { 0 },
            report.report_json,
            report.created_at,
        ],
    )?;
    Ok(())
}

#[allow(dead_code)]
pub fn list_qa_reports_for_job(conn: &Connection, job_id: &str) -> Result<Vec<QaReportRecord>> {
    let mut stmt = conn.prepare(
        "SELECT report_id, job_id, passed, report_json, created_at
         FROM qa_reports
         WHERE job_id = ?1
         ORDER BY created_at DESC",
    )?;
    let rows = stmt.query_map(params![job_id], |row| {
        let passed_int: i64 = row.get(2)?;
        Ok(QaReportRecord {
            schema_version: "1.0.0".to_string(),
            report_id: row.get(0)?,
            job_id: row.get(1)?,
            passed: passed_int != 0,
            report_json: row.get(3)?,
            created_at: row.get(4)?,
        })
    })?;
    let mut out = Vec::new();
    for r in rows {
        out.push(r?);
    }
    Ok(out)
}

// ---------------------------------------------------------------------------
// Persistent App Settings CRUD & Hadith Reference Clusters
// ---------------------------------------------------------------------------

pub fn set_setting(conn: &Connection, key: &str, value: &str) -> Result<()> {
    let now = Utc::now().to_rfc3339();
    conn.execute(
        "INSERT INTO app_settings (key, value, updated_at)
         VALUES (?1, ?2, ?3)
         ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        params![key.trim(), value, now],
    )?;
    Ok(())
}

pub fn list_settings(conn: &Connection) -> Result<std::collections::BTreeMap<String, String>> {
    let mut stmt = conn.prepare("SELECT key, value FROM app_settings ORDER BY key ASC")?;
    let rows = stmt.query_map([], |row| Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?)))?;
    let mut map = std::collections::BTreeMap::new();
    for r in rows {
        let (k, v) = r?;
        map.insert(k, v);
    }
    Ok(map)
}

#[allow(dead_code)]
pub fn link_hadith_reference(
    conn: &Connection,
    cluster_id: &str,
    hadith_id: &str,
    relation_type: &str,
    similarity_score: Option<f64>,
) -> Result<()> {
    let now = Utc::now().to_rfc3339();
    conn.execute(
        "INSERT OR REPLACE INTO hadith_references (cluster_id, hadith_id, relation_type, similarity_score, verified_by_human, created_at)
         VALUES (?1, ?2, ?3, ?4, 0, ?5)",
        params![cluster_id.trim(), hadith_id.trim(), relation_type.trim(), similarity_score, now],
    )?;
    Ok(())
}
