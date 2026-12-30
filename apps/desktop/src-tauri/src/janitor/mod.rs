use anyhow::{bail, Context, Result};
use serde::Serialize;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime};
use sysinfo::System;

pub const CACHE_CAP_BYTES: u64 = 2 * 1024 * 1024 * 1024; // 2 GB Tier-2 cap
pub const CACHE_MAX_DAYS: u64 = 7;
const CACHE_SUBDIRS: [&str; 4] = ["tmp_ocr", "previews", "voice_drafts", "qa_sheets_full"];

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

#[derive(Debug, Clone, Serialize)]
pub struct PruneReport {
    pub removed_files: usize,
    pub freed_bytes: u64,
    pub remaining_cache_bytes: u64,
    pub cap_bytes: u64,
    pub max_days: u64,
}

#[derive(Debug, Clone, Serialize)]
pub struct ArchiveReport {
    pub copied_mp4_count: usize,
    pub copied_bytes: u64,
    pub retained_project_manifests: usize,
    pub destination_dir: String,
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

fn assert_not_vault_path(path: &Path) -> Result<()> {
    for component in path.components() {
        let seg = component.as_os_str().to_string_lossy();
        if seg.eq_ignore_ascii_case("vault") {
            bail!(
                "Safety lock: refusing to prune protected Tier-3 vault path '{}'",
                path.display()
            );
        }
    }
    Ok(())
}

/// Cleans Tier-1 temporary OCR/audio drafts and Tier-2 rolling cache (`~/Library/Caches/...`).
/// NEVER touches Tier-3 protected Vault (`vault/`, including permanent `vault/approvals/qa_thumb.webp`).
pub fn clean_cache_now(cache_dir: &Path) -> Result<u64> {
    assert_not_vault_path(cache_dir)?;
    let mut freed: u64 = 0;
    for sub in CACHE_SUBDIRS {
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

struct CachedFileEntry {
    path: PathBuf,
    size: u64,
    last_used: SystemTime,
}

fn collect_files_recursive(dir: &Path, out: &mut Vec<CachedFileEntry>) -> Result<()> {
    if !dir.exists() {
        return Ok(());
    }
    for entry in fs::read_dir(dir)? {
        let entry = entry?;
        let path = entry.path();
        if path.is_dir() {
            collect_files_recursive(&path, out)?;
        } else if path.is_file() {
            let meta = entry.metadata()?;
            // Prefer accessed time for LRU, falling back to modified time.
            let last_used = meta
                .accessed()
                .ok()
                .or_else(|| meta.modified().ok())
                .unwrap_or(SystemTime::UNIX_EPOCH);
            out.push(CachedFileEntry {
                path,
                size: meta.len(),
                last_used,
            });
        }
    }
    Ok(())
}

/// LRU cache pruning respecting `cap_bytes` (default 2 GB) and `max_days` (default 7 days).
/// Strictly scoped to Tier-1/Tier-2 cache subdirectories and NEVER touches `vault/` or
/// `vault/approvals/qa_thumb.webp`.
#[allow(dead_code)]
pub fn prune_cache_lru(cache_dir: &Path, cap_bytes: u64, max_days: u64) -> Result<PruneReport> {
    assert_not_vault_path(cache_dir)?;

    let mut files = Vec::new();
    for sub in CACHE_SUBDIRS {
        collect_files_recursive(&cache_dir.join(sub), &mut files)?;
    }

    let now = SystemTime::now();
    let max_age = Duration::from_secs(max_days.saturating_mul(24 * 60 * 60));

    let mut removed_files = 0usize;
    let mut freed_bytes = 0u64;
    let mut kept = Vec::with_capacity(files.len());

    // Step 1: Drop files strictly older than max_days.
    for entry in files {
        let is_expired = now
            .duration_since(entry.last_used)
            .map(|age| age > max_age)
            .unwrap_or(false);
        if is_expired {
            if fs::remove_file(&entry.path).is_ok() {
                removed_files += 1;
                freed_bytes += entry.size;
                continue;
            }
        }
        kept.push(entry);
    }

    // Step 2: Sort oldest-first (LRU) and evict until remaining <= cap_bytes.
    kept.sort_by_key(|e| e.last_used);
    let mut remaining_bytes: u64 = kept.iter().map(|e| e.size).sum();
    for entry in kept {
        if remaining_bytes <= cap_bytes {
            break;
        }
        if fs::remove_file(&entry.path).is_ok() {
            removed_files += 1;
            freed_bytes += entry.size;
            remaining_bytes = remaining_bytes.saturating_sub(entry.size);
        }
    }

    Ok(PruneReport {
        removed_files,
        freed_bytes,
        remaining_cache_bytes: remaining_bytes,
        cap_bytes,
        max_days,
    })
}

#[allow(dead_code)]
pub fn prune_cache_default(cache_dir: &Path) -> Result<PruneReport> {
    prune_cache_lru(cache_dir, CACHE_CAP_BYTES, CACHE_MAX_DAYS)
}

fn copy_mp4s_recursive(
    src_root: &Path,
    current: &Path,
    dst_root: &Path,
    report: &mut ArchiveReport,
) -> Result<()> {
    if !current.exists() {
        return Ok(());
    }
    for entry in fs::read_dir(current)? {
        let entry = entry?;
        let path = entry.path();
        if path.is_dir() {
            copy_mp4s_recursive(src_root, &path, dst_root, report)?;
        } else if path.is_file() {
            let ext = path
                .extension()
                .and_then(|e| e.to_str())
                .unwrap_or("")
                .to_ascii_lowercase();
            let file_name = path
                .file_name()
                .and_then(|n| n.to_str())
                .unwrap_or("");
            if file_name == "project.json" {
                report.retained_project_manifests += 1;
                continue;
            }
            if ext == "mp4" {
                let rel = path.strip_prefix(src_root).unwrap_or(&path);
                let dst = dst_root.join(rel);
                if let Some(parent) = dst.parent() {
                    fs::create_dir_all(parent)?;
                }
                let bytes = fs::copy(&path, &dst).with_context(|| {
                    format!(
                        "Failed archiving {} to {}",
                        path.display(),
                        dst.display()
                    )
                })?;
                report.copied_mp4_count += 1;
                report.copied_bytes += bytes;
            }
        }
    }
    Ok(())
}

/// Copies `.mp4` exports from Tier-3 `vault/exports/` to an external SSD archive directory
/// while strictly retaining lightweight `project.json` manifests inside the local vault.
#[allow(dead_code)]
pub fn archive_exports_to_external_ssd(
    data_dir: &Path,
    external_root: &Path,
) -> Result<ArchiveReport> {
    let exports_dir = data_dir.join("vault").join("exports");
    let projects_dir = data_dir.join("vault").join("projects");
    let dst_dir = external_root.join("islamic-reel-pl-exports");
    fs::create_dir_all(&dst_dir).with_context(|| {
        format!(
            "Failed creating external archive directory '{}'",
            dst_dir.display()
        )
    })?;

    let mut report = ArchiveReport {
        copied_mp4_count: 0,
        copied_bytes: 0,
        retained_project_manifests: 0,
        destination_dir: dst_dir.to_string_lossy().to_string(),
    };

    copy_mp4s_recursive(&exports_dir, &exports_dir, &dst_dir, &mut report)?;

    // Also count retained lightweight project.json manifests in vault/projects/.
    let mut project_files = Vec::new();
    collect_files_recursive(&projects_dir, &mut project_files)?;
    report.retained_project_manifests += project_files
        .iter()
        .filter(|f| {
            f.path
                .file_name()
                .and_then(|n| n.to_str())
                .map(|n| n == "project.json")
                .unwrap_or(false)
        })
        .count();

    Ok(report)
}
