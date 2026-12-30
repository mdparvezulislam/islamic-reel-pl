// Prevents additional console window on Windows in release, harmless on macOS.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod ai_router;
mod db;
mod janitor;
mod pipeline;
mod publisher_bridge;
mod queue;
mod security;

use std::path::PathBuf;
use tauri::State;

struct AppState {
    data_dir: PathBuf,
    cache_dir: PathBuf,
    db_path: PathBuf,
    scheduler: queue::HeavyJobScheduler,
}

#[tauri::command]
fn get_system_metrics(state: State<'_, AppState>) -> janitor::SystemMetrics {
    janitor::collect_metrics(&state.data_dir, &state.cache_dir, state.scheduler.active_job())
}

#[tauri::command]
fn clean_cache(state: State<'_, AppState>) -> Result<u64, String> {
    janitor::clean_cache_now(&state.cache_dir).map_err(|e| security::redact_secrets(&e.to_string()))
}

#[tauri::command]
fn backup_database(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let ts = chrono::Utc::now().format("%Y%m%dT%H%M%SZ");
    let dest = state.data_dir.join("vault/backups").join(format!("hadith_studio_{ts}.db"));
    let ok = db::backup_and_verify(&state.db_path, &dest)
        .map_err(|e| security::redact_secrets(&e.to_string()))?;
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
            get_vault_info
        ])
        .run(tauri::generate_context!())
        .expect("error while running islamic-reel-pl desktop studio");
}
