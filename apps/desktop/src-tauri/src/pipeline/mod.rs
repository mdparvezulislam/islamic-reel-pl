use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

/// Computes deterministic content-addressed stage hash:
/// SHA-256(upstream_hashes + stage_config + schema_version + code_version).
/// Changing only voice config invalidates voice -> align -> render, never OCR or script.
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
