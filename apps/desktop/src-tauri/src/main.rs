// Prevents additional console window on Windows in release, harmless on macOS.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod ai_router;
mod db;
mod dedupe;
mod janitor;
mod pipeline;
mod planner;
mod publisher_bridge;
mod queue;
mod security;

#[cfg(test)]
mod tests;

use chrono::{NaiveDate, Utc};
use db::models::{HadithInsert, HadithRecord, LexiconEntry, LexiconEntryInput};
use std::path::PathBuf;
use tauri::State;

struct AppState {
    data_dir: PathBuf,
    cache_dir: PathBuf,
    db_path: PathBuf,
    scheduler: queue::HeavyJobScheduler,
}

fn redact_err<E: std::fmt::Display>(err: E) -> String {
    security::redact_secrets(&err.to_string())
}

#[tauri::command]
fn get_system_metrics(state: State<'_, AppState>) -> janitor::SystemMetrics {
    janitor::collect_metrics(&state.data_dir, &state.cache_dir, state.scheduler.active_job())
}

#[tauri::command]
fn clean_cache(state: State<'_, AppState>) -> Result<u64, String> {
    janitor::clean_cache_now(&state.cache_dir).map_err(redact_err)
}

#[tauri::command]
fn backup_database(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let ts = Utc::now().format("%Y%m%dT%H%M%SZ");
    let dest = state
        .data_dir
        .join("vault/backups")
        .join(format!("hadith_studio_{ts}.db"));
    let ok = db::backup_and_verify(&state.db_path, &dest).map_err(redact_err)?;
    Ok(serde_json::json!({
        "backup_path": dest.to_string_lossy(),
        "integrity_ok": ok
    }))
}

#[tauri::command]
fn get_vault_info(state: State<'_, AppState>) -> serde_json::Value {
    serde_json::json!({
        "bundle_id": db::APP_BUNDLE_ID,
        "data_dir": state.data_dir.to_string_lossy(),
        "cache_dir": state.cache_dir.to_string_lossy(),
        "db_path": state.db_path.to_string_lossy(),
        "schema_contracts_count": db::generated_manifest::SCHEMA_CONTRACTS.len(),
        "ai_router": ai_router::router_status(),
        "publisher_bridge": publisher_bridge::current_bridge_config(),
    })
}

#[tauri::command]
fn list_hadiths(
    state: State<'_, AppState>,
    status: Option<String>,
    limit: Option<i64>,
    offset: Option<i64>,
) -> Result<Vec<HadithRecord>, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::list_hadiths(&conn, status.as_deref(), limit, offset).map_err(redact_err)
}

#[tauri::command]
fn insert_hadith(
    state: State<'_, AppState>,
    record: HadithInsert,
) -> Result<HadithRecord, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::insert_hadith(&conn, &record).map_err(redact_err)
}

#[tauri::command]
fn list_lexicon(state: State<'_, AppState>) -> Result<Vec<LexiconEntry>, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::list_lexicon(&conn).map_err(redact_err)
}

#[tauri::command]
fn upsert_lexicon_entry(
    state: State<'_, AppState>,
    entry: LexiconEntryInput,
) -> Result<LexiconEntry, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::upsert_lexicon_entry(&conn, &entry).map_err(redact_err)
}

#[tauri::command]
fn run_daily_plan(
    date: Option<String>,
    hijri_month: Option<u8>,
    previous_mood: Option<String>,
    count: Option<usize>,
) -> Result<planner::DailyPlan, String> {
    let target_date = match date.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
        Some(raw) => NaiveDate::parse_from_str(raw, "%Y-%m-%d").map_err(redact_err)?,
        None => Utc::now().date_naive(),
    };
    Ok(planner::build_daily_plan(
        target_date,
        hijri_month,
        previous_mood.as_deref(),
        count.unwrap_or(1),
    ))
}

#[tauri::command]
fn generate_launchd_plist(
    state: State<'_, AppState>,
    repo_root: Option<String>,
    hour: u8,
    minute: u8,
    count: u32,
) -> Result<String, String> {
    let root = match repo_root.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
        Some(custom) => PathBuf::from(custom),
        None => std::env::current_dir().map_err(redact_err)?,
    };
    queue::generate_launchd_plist(&root, &state.data_dir, hour, minute, count).map_err(redact_err)
}

#[tauri::command]
fn check_stage_invalidation(stage: String) -> Result<Vec<String>, String> {
    pipeline::invalidate_from_stage(&stage)
        .map(|stages| stages.into_iter().map(str::to_string).collect())
        .map_err(redact_err)
}

#[tauri::command]
fn claim_idempotent_publish(
    state: State<'_, AppState>,
    idempotency_key: String,
    job_id: String,
    platform: String,
) -> Result<publisher_bridge::PublishClaimResult, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    publisher_bridge::claim_publish_attempt(&conn, &idempotency_key, &job_id, &platform)
        .map_err(redact_err)
}

fn main() {
    let data_dir = db::default_data_dir();
    let cache_dir = db::default_cache_dir();
    let db_path = db::init_database(&data_dir, &cache_dir)
        .expect("Failed to initialize macOS Application Support SQLite vault");

    let state = AppState {
        data_dir,
        cache_dir,
        db_path,
        scheduler: queue::HeavyJobScheduler::new(),
    };

    tauri::Builder::default()
        .manage(state)
        .invoke_handler(tauri::generate_handler![
            get_system_metrics,
            clean_cache,
            backup_database,
            get_vault_info,
            list_hadiths,
            insert_hadith,
            list_lexicon,
            upsert_lexicon_entry,
            run_daily_plan,
            generate_launchd_plist,
            check_stage_invalidation,
            claim_idempotent_publish
        ])
        .run(tauri::generate_context!())
        .expect("error while running islamic-reel-pl desktop studio");
}
