use anyhow::{bail, Result};
use chrono::Utc;
use rusqlite::{params, Connection, OptionalExtension};
use serde::Serialize;
use std::sync::{Arc, Mutex as StdMutex};
use tokio::sync::{Mutex, OwnedMutexGuard};

pub const HEAVY_JOB_RESOURCE_KEY: &str = "m1_heavy_job";
pub const DEFAULT_LEASE_TTL_SEC: i64 = 180;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct JobLeaseRecord {
    pub resource_key: String,
    pub owner_pid: u32,
    pub job_label: String,
    pub acquired_at: String,
    pub heartbeat_at: String,
    pub expires_at_epoch_sec: i64,
}

/// Fixed Single Heavy-Job Mutex protecting Mac Mini M1 (8 GB Unified RAM).
/// Uses a separate `StdMutex<Option<String>>` for `active_job()` so inspecting
/// the running job NEVER suffers the `try_lock() -> None` bug while locked!
#[derive(Clone, Default)]
pub struct HeavyJobScheduler {
    lock: Arc<Mutex<()>>,
    active_label: Arc<StdMutex<Option<String>>>,
}

pub struct HeavyJobGuard {
    _permit: OwnedMutexGuard<()>,
    active_label: Arc<StdMutex<Option<String>>>,
}

impl Drop for HeavyJobGuard {
    fn drop(&mut self) {
        if let Ok(mut slot) = self.active_label.lock() {
            *slot = None;
        }
    }
}

impl HeavyJobScheduler {
    pub fn new() -> Self {
        Self {
            lock: Arc::new(Mutex::new(())),
            active_label: Arc::new(StdMutex::new(None)),
        }
    }

    pub async fn acquire(&self, job_label: impl Into<String>) -> HeavyJobGuard {
        let permit = self.lock.clone().lock_owned().await;
        if let Ok(mut slot) = self.active_label.lock() {
            *slot = Some(job_label.into());
        }
        HeavyJobGuard {
            _permit: permit,
            active_label: self.active_label.clone(),
        }
    }

    /// Always returns the currently running job label EVEN while the async mutex is held!
    pub fn active_job(&self) -> Option<String> {
        self.active_label.lock().ok().and_then(|g| g.clone())
    }
}

/// Recovers any crashed/stale DB lease whose `expires_at_epoch_sec <= now_epoch_sec`.
pub fn recover_expired_leases(conn: &Connection, now_epoch_sec: i64) -> Result<usize> {
    let deleted = conn.execute(
        "DELETE FROM job_leases WHERE expires_at_epoch_sec <= ?1",
        params![now_epoch_sec],
    )?;
    Ok(deleted)
}

/// Acquires a durable SQLite job lease after recovering any expired crashed lease.
pub fn acquire_db_lease(
    conn: &Connection,
    resource_key: &str,
    owner_pid: u32,
    job_label: &str,
    ttl_sec: i64,
    now_epoch_sec: i64,
) -> Result<JobLeaseRecord> {
    if job_label.trim().is_empty() {
        bail!("job_label must not be empty");
    }
    let ttl = ttl_sec.max(10);
    let expires_at = now_epoch_sec + ttl;
    let now_iso = Utc::now().to_rfc3339();

    recover_expired_leases(conn, now_epoch_sec)?;

    let existing: Option<JobLeaseRecord> = get_db_lease(conn, resource_key)?;
    if let Some(active) = existing {
        if active.owner_pid != owner_pid {
            bail!(
                "Heavy job resource '{resource_key}' is leased by pid {} ('{}') until epoch {}",
                active.owner_pid,
                active.job_label,
                active.expires_at_epoch_sec
            );
        }
    }

    conn.execute(
        "INSERT INTO job_leases (resource_key, owner_pid, job_label, acquired_at, heartbeat_at, expires_at_epoch_sec)
         VALUES (?1, ?2, ?3, ?4, ?4, ?5)
         ON CONFLICT(resource_key) DO UPDATE SET
           owner_pid = excluded.owner_pid,
           job_label = excluded.job_label,
           heartbeat_at = excluded.heartbeat_at,
           expires_at_epoch_sec = excluded.expires_at_epoch_sec",
        params![resource_key, owner_pid, job_label, now_iso, expires_at],
    )?;

    Ok(JobLeaseRecord {
        resource_key: resource_key.to_string(),
        owner_pid,
        job_label: job_label.to_string(),
        acquired_at: now_iso.clone(),
        heartbeat_at: now_iso,
        expires_at_epoch_sec: expires_at,
    })
}

pub fn heartbeat_db_lease(
    conn: &Connection,
    resource_key: &str,
    owner_pid: u32,
    ttl_sec: i64,
    now_epoch_sec: i64,
) -> Result<bool> {
    let now_iso = Utc::now().to_rfc3339();
    let expires_at = now_epoch_sec + ttl_sec.max(10);
    let updated = conn.execute(
        "UPDATE job_leases
         SET heartbeat_at = ?1, expires_at_epoch_sec = ?2
         WHERE resource_key = ?3 AND owner_pid = ?4",
        params![now_iso, expires_at, resource_key, owner_pid],
    )?;
    Ok(updated > 0)
}

pub fn release_db_lease(conn: &Connection, resource_key: &str, owner_pid: u32) -> Result<bool> {
    let deleted = conn.execute(
        "DELETE FROM job_leases WHERE resource_key = ?1 AND owner_pid = ?2",
        params![resource_key, owner_pid],
    )?;
    Ok(deleted > 0)
}

pub fn get_db_lease(conn: &Connection, resource_key: &str) -> Result<Option<JobLeaseRecord>> {
    conn.query_row(
        "SELECT resource_key, owner_pid, job_label, acquired_at, heartbeat_at, expires_at_epoch_sec
         FROM job_leases WHERE resource_key = ?1",
        params![resource_key],
        |row| {
            Ok(JobLeaseRecord {
                resource_key: row.get(0)?,
                owner_pid: row.get::<_, i64>(1)? as u32,
                job_label: row.get(2)?,
                acquired_at: row.get(3)?,
                heartbeat_at: row.get(4)?,
                expires_at_epoch_sec: row.get(5)?,
            })
        },
    )
    .optional()
    .map_err(Into::into)
}

fn xml_escape(value: &str) -> String {
    value
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&apos;")
}

/// Generates a macOS launchd `.plist` for overnight sequential daily rendering.
pub fn generate_launchd_plist(
    repo_root: &str,
    data_dir: &str,
    hour: u8,
    minute: u8,
    count: u32,
) -> Result<String> {
    if hour > 23 {
        bail!("Invalid launchd hour: {hour} (must be 0..=23)");
    }
    if minute > 59 {
        bail!("Invalid launchd minute: {minute} (must be 0..=59)");
    }
    if count == 0 {
        bail!("Daily count must be >= 1");
    }

    let script_path = format!("{}/scripts/hms.sh", repo_root.trim_end_matches('/'));
    let log_out = format!("{}/vault/launchd_stdout.log", data_dir.trim_end_matches('/'));
    let log_err = format!("{}/vault/launchd_stderr.log", data_dir.trim_end_matches('/'));

    Ok(format!(
        r#"<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.projuktilabs.islamic-reel-pl.daily</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>{script}</string>
    <string>run-daily</string>
    <string>--count</string>
    <string>{count}</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>ISLAMIC_REEL_DATA_DIR</key>
    <string>{data_dir}</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>{hour}</integer>
    <key>Minute</key>
    <integer>{minute}</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>{log_out}</string>
  <key>StandardErrorPath</key>
  <string>{log_err}</string>
</dict>
</plist>
"#,
        script = xml_escape(&script_path),
        count = count,
        data_dir = xml_escape(data_dir),
        hour = hour,
        minute = minute,
        log_out = xml_escape(&log_out),
        log_err = xml_escape(&log_err),
    ))
}
