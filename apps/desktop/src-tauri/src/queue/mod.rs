use anyhow::{bail, Result};
use std::path::Path;
use std::sync::Arc;
use tokio::sync::{Mutex, OwnedMutexGuard};

pub const LAUNCHD_LABEL: &str = "com.projuktilabs.islamic-reel-pl.daily";

/// Global Single Heavy-Job Mutex protecting Mac Mini M1 (8 GB Unified RAM).
/// Guarantees Ollama (qwen3:4b), Playwright/Three.js rendering, mlx-whisper,
/// and Blender NEVER execute concurrently.
#[derive(Clone, Default)]
pub struct HeavyJobScheduler {
    lock: Arc<Mutex<Option<String>>>,
}

impl HeavyJobScheduler {
    pub fn new() -> Self {
        Self {
            lock: Arc::new(Mutex::new(None)),
        }
    }

    #[allow(dead_code)]
    pub async fn acquire(&self, job_label: impl Into<String>) -> OwnedMutexGuard<Option<String>> {
        let mut guard = self.lock.clone().lock_owned().await;
        *guard = Some(job_label.into());
        guard
    }

    pub fn active_job(&self) -> Option<String> {
        self.lock.try_lock().ok().and_then(|g| g.clone())
    }
}

fn xml_escape(input: &str) -> String {
    input
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&apos;")
}

/// Generates a macOS `launchd` `.plist` schedule targeting `scripts/hms.sh run-daily --count <N>`.
pub fn generate_launchd_plist(
    repo_root: &Path,
    data_dir: &Path,
    hour: u8,
    minute: u8,
    count: u32,
) -> Result<String> {
    if hour > 23 {
        bail!("launchd hour must be 0..=23, got {hour}");
    }
    if minute > 59 {
        bail!("launchd minute must be 0..=59, got {minute}");
    }
    if count == 0 {
        bail!("launchd daily count must be >= 1");
    }

    let script_path = repo_root.join("scripts").join("hms.sh");
    let logs_dir = data_dir.join("vault").join("logs");
    let stdout_log = logs_dir.join("launchd_daily.out.log");
    let stderr_log = logs_dir.join("launchd_daily.err.log");

    let script_xml = xml_escape(&script_path.to_string_lossy());
    let repo_xml = xml_escape(&repo_root.to_string_lossy());
    let data_xml = xml_escape(&data_dir.to_string_lossy());
    let stdout_xml = xml_escape(&stdout_log.to_string_lossy());
    let stderr_xml = xml_escape(&stderr_log.to_string_lossy());

    Ok(format!(
        r#"<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{LAUNCHD_LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>{script_xml}</string>
        <string>run-daily</string>
        <string>--count</string>
        <string>{count}</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{repo_xml}</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>ISLAMIC_REEL_DATA_DIR</key>
        <string>{data_xml}</string>
    </dict>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>{hour}</integer>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>{stdout_xml}</string>
    <key>StandardErrorPath</key>
    <string>{stderr_xml}</string>
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
"#
    ))
}
