pub mod generated_manifest;
pub mod models;

use anyhow::{Context, Result};
use rusqlite::Connection;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

pub const APP_BUNDLE_ID: &str = "com.projuktilabs.islamic-reel-pl";
pub const INITIAL_MIGRATION_SQL: &str = include_str!("../../migrations/0001_initial.sql");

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
    home.join("Library").join("Application Support").join(APP_BUNDLE_ID)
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

pub fn init_database(data_dir: &Path, cache_dir: &Path) -> Result<PathBuf> {
    ensure_storage_dirs(data_dir, cache_dir)?;
    let db_path = data_dir.join("vault").join("hadith_studio.db");
    let conn = Connection::open(&db_path)
        .with_context(|| format!("Failed opening SQLite DB at {}", db_path.display()))?;
    conn.execute_batch(INITIAL_MIGRATION_SQL)
        .context("Failed executing 0001_initial.sql migration")?;
    Ok(db_path)
}

/// Runs periodic WAL checkpoint to keep WAL files compact on M1 SSD.
pub fn wal_checkpoint_truncate(db_path: &Path) -> Result<()> {
    let conn = Connection::open(db_path)?;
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
    let conn = Connection::open(db_path)?;
    let escaped = backup_dest.to_string_lossy().replace('\'', "''");
    conn.execute_batch(&format!("VACUUM INTO '{escaped}';"))?;

    let verify_conn = Connection::open(backup_dest)?;
    let result: String = verify_conn.query_row("PRAGMA integrity_check;", [], |r| r.get(0))?;
    Ok(result.eq_ignore_ascii_case("ok"))
}
