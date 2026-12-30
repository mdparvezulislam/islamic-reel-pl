use anyhow::Result;
use serde::Serialize;
use std::fs;
use std::path::Path;
use sysinfo::System;

pub const CACHE_CAP_BYTES: u64 = 2 * 1024 * 1024 * 1024; // 2 GB Tier-2 cap
pub const CACHE_MAX_DAYS: u64 = 7;

#[derive(Debug, Clone, Serialize)]
pub struct SystemMetrics {
    pub ram_used_mb: u64,
    pub ram_total_mb: u64,
    pub ram_pressure_pct: f64,
    pub cache_size_bytes: u64,
    pub cache_cap_bytes: u64,
    pub vault_size_bytes: u64,
    pub library_size_bytes: u64,
    pub exports_size_bytes: u64,
    pub approvals_proof_bytes: u64,
    pub active_heavy_job: Option<String>,
    pub ollama_loaded: bool,
}

fn dir_size(path: &Path) -> u64 {
    let Ok(entries) = fs::read_dir(path) else {
        return 0;
    };
    entries
        .flatten()
        .map(|entry| {
            let p = entry.path();
            if p.is_dir() {
                dir_size(&p)
            } else {
                entry.metadata().map(|m| m.len()).unwrap_or(0)
            }
        })
        .sum()
}

pub fn collect_metrics(
    data_dir: &Path,
    cache_dir: &Path,
    active_heavy_job: Option<String>,
) -> SystemMetrics {
    let mut sys = System::new_all();
    sys.refresh_memory();
    let ram_total_mb = sys.total_memory() / (1024 * 1024);
    let ram_used_mb = sys.used_memory() / (1024 * 1024);
    let ram_pressure_pct = if ram_total_mb > 0 {
        (ram_used_mb as f64 / ram_total_mb as f64) * 100.0
    } else {
        0.0
    };

    SystemMetrics {
        ram_used_mb,
        ram_total_mb,
        ram_pressure_pct,
        cache_size_bytes: dir_size(cache_dir),
        cache_cap_bytes: CACHE_CAP_BYTES,
        vault_size_bytes: dir_size(&data_dir.join("vault")),
        library_size_bytes: dir_size(&data_dir.join("library")),
        exports_size_bytes: dir_size(&data_dir.join("vault").join("exports")),
        approvals_proof_bytes: dir_size(&data_dir.join("vault").join("approvals")),
        active_heavy_job,
        ollama_loaded: false,
    }
}

/// Cleans Tier-1 temporary OCR/audio drafts and Tier-2 rolling cache (`~/Library/Caches/...`).
/// NEVER touches Tier-3 protected Vault (`vault/`, including permanent `vault/approvals/qa_thumb.webp`).
pub fn clean_cache_now(cache_dir: &Path) -> Result<u64> {
    let mut freed: u64 = 0;
    for sub in ["tmp_ocr", "previews", "voice_drafts", "qa_sheets_full"] {
        let target = cache_dir.join(sub);
        if !target.exists() {
            continue;
        }
        for entry in fs::read_dir(&target)? {
            let entry = entry?;
            let path = entry.path();
            if path.is_file() {
                freed += entry.metadata().map(|m| m.len()).unwrap_or(0);
                let _ = fs::remove_file(&path);
            } else if path.is_dir() {
                freed += dir_size(&path);
                let _ = fs::remove_dir_all(&path);
            }
        }
    }
    Ok(freed)
}
