// Prevents additional console window on Windows in release, harmless on macOS.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod ai_router;
mod db;
mod dedupe;
mod janitor;
mod local_api;
mod pipeline;
mod planner;
mod publisher_bridge;
mod queue;
mod security;

#[cfg(test)]
mod tests;

use std::collections::BTreeMap;
use std::net::TcpStream;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tauri::{RunEvent, State};

struct AppState {
    data_dir: PathBuf,
    cache_dir: PathBuf,
    db_path: PathBuf,
    local_api_url: String,
    /// Per-launch bearer token required by every mutating local-API route.
    api_token: Arc<String>,
    scheduler: queue::HeavyJobScheduler,
}

fn ensure_ollama_if_installed() -> Option<Child> {
    // Only start Ollama if nothing is already listening on 127.0.0.1:11434
    if TcpStream::connect_timeout(
        &"127.0.0.1:11434".parse().ok()?,
        Duration::from_millis(200),
    )
    .is_ok()
    {
        return None;
    }
    let candidates = ["/opt/homebrew/bin/ollama", "/usr/local/bin/ollama", "ollama"];
    for bin in candidates {
        if bin.starts_with('/') && !std::path::Path::new(bin).exists() {
            continue;
        }
        if let Ok(child) = Command::new(bin)
            .arg("serve")
            .env("OLLAMA_KEEP_ALIVE", "0s")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
        {
            return Some(child);
        }
    }
    None
}

fn cleanup_on_exit(ollama_child: &Arc<Mutex<Option<Child>>>, cache_dir: &PathBuf) {
    if let Ok(mut guard) = ollama_child.lock() {
        if let Some(mut child) = guard.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
    // Reset stale active flag so next launch starts clean
    let prog = cache_dir.join("job_progress.json");
    if let Ok(raw) = std::fs::read_to_string(&prog) {
        if let Ok(mut v) = serde_json::from_str::<serde_json::Value>(&raw) {
            if v.get("active").and_then(|x| x.as_bool()).unwrap_or(false) {
                v["active"] = serde_json::json!(false);
                v["stage"] = serde_json::json!("Stopped");
                v["detail"] = serde_json::json!("App closed cleanly");
                let _ = std::fs::write(&prog, v.to_string());
            }
        }
    }
}

#[tauri::command]
fn get_local_api_url(state: State<'_, AppState>) -> String {
    state.local_api_url.clone()
}

#[tauri::command]
fn get_api_token(state: State<'_, AppState>) -> String {
    state.api_token.as_str().to_string()
}

fn redact_err(err: impl std::fmt::Display) -> String {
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
    let ts = chrono::Utc::now().format("%Y%m%dT%H%M%SZ");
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
        "vector_backend": "rust_in_process_cosine_f32",
        "schema_contracts_count": db::generated_manifest::SCHEMA_CONTRACTS.len(),
        "active_heavy_job": state.scheduler.active_job(),
        "ai_router": ai_router::router_status(),
        "publisher_bridge": publisher_bridge::current_bridge_config(),
    })
}

#[tauri::command]
fn list_settings(state: State<'_, AppState>) -> Result<BTreeMap<String, String>, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::list_settings(&conn).map_err(redact_err)
}

#[tauri::command]
fn save_setting(
    state: State<'_, AppState>,
    key: String,
    value: String,
) -> Result<bool, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::set_setting(&conn, &key, &value).map_err(redact_err)?;
    Ok(true)
}

#[tauri::command]
fn acquire_job_lease(
    state: State<'_, AppState>,
    job_label: String,
    ttl_sec: Option<i64>,
) -> Result<queue::JobLeaseRecord, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    let now = chrono::Utc::now().timestamp();
    queue::acquire_db_lease(
        &conn,
        queue::HEAVY_JOB_RESOURCE_KEY,
        std::process::id(),
        &job_label,
        ttl_sec.unwrap_or(queue::DEFAULT_LEASE_TTL_SEC),
        now,
    )
    .map_err(redact_err)
}

#[tauri::command]
fn release_job_lease(state: State<'_, AppState>) -> Result<bool, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    queue::release_db_lease(&conn, queue::HEAVY_JOB_RESOURCE_KEY, std::process::id())
        .map_err(redact_err)
}

#[tauri::command]
fn list_hadiths(
    state: State<'_, AppState>,
    status_filter: Option<String>,
    limit: Option<i64>,
    offset: Option<i64>,
) -> Result<Vec<db::models::HadithRecord>, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::list_hadiths(&conn, status_filter.as_deref(), limit, offset).map_err(redact_err)
}

#[tauri::command]
fn insert_hadith(
    state: State<'_, AppState>,
    record: db::models::HadithInsert,
) -> Result<db::models::HadithRecord, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::insert_hadith(&conn, &record).map_err(redact_err)
}

#[tauri::command]
fn list_lexicon(state: State<'_, AppState>) -> Result<Vec<db::models::LexiconEntry>, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::list_lexicon(&conn).map_err(redact_err)
}

#[tauri::command]
fn upsert_lexicon_entry(
    state: State<'_, AppState>,
    entry: db::models::LexiconEntryInput,
) -> Result<db::models::LexiconEntry, String> {
    let conn = db::open_connection(&state.db_path).map_err(redact_err)?;
    db::upsert_lexicon_entry(&conn, &entry).map_err(redact_err)
}

#[tauri::command]
fn run_daily_plan(
    iso_date: Option<String>,
    last_mood: Option<String>,
    count: Option<usize>,
) -> Result<planner::DailyPlan, String> {
    let date = if let Some(raw) = iso_date.filter(|s| !s.trim().is_empty()) {
        chrono::NaiveDate::parse_from_str(raw.trim(), "%Y-%m-%d").map_err(redact_err)?
    } else {
        chrono::Utc::now().date_naive()
    };
    Ok(planner::build_daily_plan(
        date,
        None,
        last_mood.as_deref(),
        count.unwrap_or(1),
    ))
}

#[tauri::command]
fn generate_launchd_plist(
    state: State<'_, AppState>,
    repo_root: String,
    hour: u8,
    minute: u8,
    count: u32,
) -> Result<String, String> {
    queue::generate_launchd_plist(
        &repo_root,
        &state.data_dir.to_string_lossy(),
        hour,
        minute,
        count,
    )
    .map_err(redact_err)
}

#[tauri::command]
fn check_stage_invalidation(stage: String) -> Result<Vec<&'static str>, String> {
    pipeline::invalidate_from_stage(&stage).map_err(redact_err)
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

fn ensure_macos_path() {
    // Finder/Dock-launched macOS .app bundles only get `/usr/bin:/bin:/usr/sbin:/sbin`!
    // Prepend Homebrew & local tool bins so ffmpeg, ffprobe, node, and ollama always resolve.
    let home = std::env::var("HOME").unwrap_or_default();
    let extra = [
        "/opt/homebrew/bin".to_string(),
        "/opt/homebrew/sbin".to_string(),
        "/usr/local/bin".to_string(),
        format!("{home}/.local/bin"),
        format!("{home}/.cargo/bin"),
    ];
    let current = std::env::var("PATH").unwrap_or_else(|_| "/usr/bin:/bin:/usr/sbin:/sbin".into());
    let mut parts: Vec<String> = Vec::new();
    for p in extra.iter().map(String::as_str).chain(current.split(':')) {
        if !p.is_empty() && !parts.iter().any(|x| x == p) {
            parts.push(p.to_string());
        }
    }
    std::env::set_var("PATH", parts.join(":"));
}

/// Loads `.env.local` (KEY=VALUE lines) into the process env so `security::redact_secrets`
/// can actually see the configured secrets. Existing env vars win (setdefault).
fn load_env_local_for_redaction(data_dir: &PathBuf) {
    let repo_root = local_api::LocalApiContext::resolve_repo_root();
    let candidates = [
        repo_root.join(".env.local"),
        data_dir.join(".env.local"),
    ];
    for path in candidates {
        if let Ok(raw) = std::fs::read_to_string(&path) {
            for line in raw.lines() {
                let line = line.trim();
                if line.is_empty() || line.starts_with('#') || !line.contains('=') {
                    continue;
                }
                let (k, v) = line.split_once('=').unwrap();
                let k = k.trim().to_string();
                let v = v.trim().trim_matches('"').trim_matches('\'').to_string();
                if !k.is_empty() && !v.is_empty() {
                    std::env::set_var(&k, v);
                }
            }
        }
    }
}

/// Marks stale `RUNNING`/`FAILED` pipeline rows from a previous abnormal exit as
/// `INTERRUPTED` so the UI never shows a job that can never finish.
fn recover_stale_pipeline_jobs(conn: &rusqlite::Connection) {
    let _ = conn.execute(
        "UPDATE pipeline_jobs SET status = 'FAILED', updated_at = datetime('now')
         WHERE status = 'RUNNING' AND updated_at < datetime('now', '-6 hours')",
        [],
    );
}

fn main() {
    ensure_macos_path();
    let data_dir = db::default_data_dir();
    let cache_dir = db::default_cache_dir();
    let db_path = db::init_database(&data_dir, &cache_dir)
        .expect("Failed to initialize macOS Application Support SQLite vault");

    // Recover any stale/crashed job leases from prior abnormal exits + stale pipeline rows.
    if let Ok(conn) = db::open_connection(&db_path) {
        let _ = queue::recover_expired_leases(&conn, chrono::Utc::now().timestamp());
        recover_stale_pipeline_jobs(&conn);
    }

    // Load secrets into env so error redaction works for Python-worker errors too.
    load_env_local_for_redaction(&data_dir);

    let repo_root = local_api::LocalApiContext::resolve_repo_root();
    security::init_secret_redactor(&repo_root);

    // Per-launch bearer token for the loopback local API (mutating routes only).
    let api_token = Arc::new({
        use sha2::{Digest, Sha256};
        let mut hasher = Sha256::new();
        hasher.update(std::process::id().to_le_bytes());
        hasher.update(std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_nanos())
            .unwrap_or(0)
            .to_le_bytes());
        hasher.update(data_dir.to_string_lossy().as_bytes());
        hex::encode(hasher.finalize())
    });

    let api_ctx = local_api::LocalApiContext {
        repo_root,
        data_dir: data_dir.clone(),
        cache_dir: cache_dir.clone(),
        active_job: std::sync::Arc::new(std::sync::Mutex::new(None)),
        api_token: Arc::clone(&api_token),
    };
    let local_api_url = tauri::async_runtime::block_on(local_api::start_local_api(api_ctx))
        .unwrap_or_else(|_| "http://127.0.0.1:14210".to_string());

    // Persist the token (cache dir, chmod 600) so the Vite dev middleware can require it.
    let token_file = cache_dir.join("api_token");
    let _ = std::fs::create_dir_all(&cache_dir);
    let _ = std::fs::write(&token_file, api_token.as_str());
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = std::fs::set_permissions(&token_file, std::fs::Permissions::from_mode(0o600));
    }

    // Auto-start Ollama sidecar on Mac app launch (only if installed & not already running)
    let ollama_child: Arc<Mutex<Option<Child>>> = Arc::new(Mutex::new(ensure_ollama_if_installed()));
    let ollama_for_exit = Arc::clone(&ollama_child);
    let cache_for_exit = cache_dir.clone();

    let state = AppState {
        data_dir,
        cache_dir,
        db_path,
        local_api_url,
        api_token,
        scheduler: queue::HeavyJobScheduler::new(),
    };

    let app = tauri::Builder::default()
        .manage(state)
        .invoke_handler(tauri::generate_handler![
            get_local_api_url,
            get_api_token,
            get_system_metrics,
            clean_cache,
            backup_database,
            get_vault_info,
            list_settings,
            save_setting,
            acquire_job_lease,
            release_job_lease,
            list_hadiths,
            insert_hadith,
            list_lexicon,
            upsert_lexicon_entry,
            run_daily_plan,
            generate_launchd_plist,
            check_stage_invalidation,
            claim_idempotent_publish
        ])
        .build(tauri::generate_context!())
        .expect("error while building islamic-reel-pl desktop studio");

    app.run(move |_app_handle, event| {
        if matches!(event, RunEvent::Exit) {
            cleanup_on_exit(&ollama_for_exit, &cache_for_exit);
        }
    });
}
