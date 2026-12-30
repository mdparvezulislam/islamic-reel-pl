use anyhow::{bail, Context, Result};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct EmbeddingModelLock {
    pub model: String,
    pub version: String,
    pub dim: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SimilarityMatch {
    pub hadith_id: String,
    pub score: f64,
    pub model: String,
    pub version: String,
    pub dim: usize,
}

/// Normalizes Arabic and Bangla text for deterministic fingerprinting and SimHash:
/// - Removes Arabic diacritics (harakat/tashkeel) and tatweel
/// - Normalizes common Arabic Alef / Ya / Ta Marbuta variants
/// - Collapses punctuation & whitespace to single ASCII spaces
/// - Lowercases ASCII characters
pub fn normalize_text(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    let mut last_was_space = true;

    for ch in input.chars() {
        // Strip Arabic harakat / tashkeel / tatweel / zero-width joiners not affecting core letters
        if matches!(
            ch,
            '\u{0610}'..='\u{061A}'
                | '\u{0640}'
                | '\u{064B}'..='\u{065F}'
                | '\u{0670}'
                | '\u{06D6}'..='\u{06DC}'
                | '\u{06DF}'..='\u{06E8}'
                | '\u{06EA}'..='\u{06ED}'
                | '\u{200B}'
                | '\u{200E}'
                | '\u{200F}'
        ) {
            continue;
        }

        let mapped = match ch {
            // Normalize Arabic Alef variants
            '\u{0622}' | '\u{0623}' | '\u{0625}' | '\u{0671}' => '\u{0627}',
            // Alef Maqsura -> Ya
            '\u{0649}' => '\u{064A}',
            // Ta Marbuta -> Ha
            '\u{0629}' => '\u{0647}',
            // Normalize Bangla danda / Arabic comma / punctuation to space
            '।' | '،' | '؛' | '؟' | ',' | '.' | ';' | ':' | '!' | '?' | '"' | '\'' | '(' | ')'
            | '[' | ']' | '{' | '}' | '-' | '—' | '–' | '/' | '\\' => {
                if !last_was_space {
                    out.push(' ');
                    last_was_space = true;
                }
                continue;
            }
            c if c.is_whitespace() => {
                if !last_was_space {
                    out.push(' ');
                    last_was_space = true;
                }
                continue;
            }
            c if c.is_ascii() => c.to_ascii_lowercase(),
            c => c,
        };

        out.push(mapped);
        last_was_space = false;
    }

    if out.ends_with(' ') {
        out.pop();
    }
    out
}

/// Computes deterministic SHA-256 fingerprint over normalized Arabic+Bangla text.
pub fn normalized_sha256(text: &str) -> String {
    let normalized = normalize_text(text);
    let mut hasher = Sha256::new();
    hasher.update(normalized.as_bytes());
    hex::encode(hasher.finalize())
}

fn token_hash_64(token: &str) -> u64 {
    let mut hasher = Sha256::new();
    hasher.update(token.as_bytes());
    let digest = hasher.finalize();
    let mut bytes = [0u8; 8];
    bytes.copy_from_slice(&digest[..8]);
    u64::from_be_bytes(bytes)
}

/// Computes a 64-bit SimHash over normalized Arabic+Bangla word tokens (and bigrams when available).
pub fn compute_simhash(text: &str) -> u64 {
    let normalized = normalize_text(text);
    let tokens: Vec<&str> = normalized.split_whitespace().collect();
    if tokens.is_empty() {
        return 0;
    }

    let mut weights = [0i32; 64];
    let mut add_feature = |feature: &str, w: i32| {
        let h = token_hash_64(feature);
        for (bit, slot) in weights.iter_mut().enumerate() {
            if (h >> bit) & 1 == 1 {
                *slot += w;
            } else {
                *slot -= w;
            }
        }
    };

    for tok in &tokens {
        add_feature(tok, 1);
    }
    // Include adjacent bigrams for stronger short-Hadith discrimination.
    for pair in tokens.windows(2) {
        let bigram = format!("{}_{}", pair[0], pair[1]);
        add_feature(&bigram, 1);
    }

    let mut fingerprint: u64 = 0;
    for (bit, slot) in weights.iter().enumerate() {
        if *slot >= 0 {
            fingerprint |= 1u64 << bit;
        }
    }
    fingerprint
}

/// Formats 64-bit SimHash as 16-char lowercase hex matching `hadith_record.schema.json`.
pub fn simhash_hex(text: &str) -> String {
    format!("{:016x}", compute_simhash(text))
}

/// Computes bitwise Hamming distance between two 64-bit SimHash fingerprints (0..=64).
pub fn hamming_distance(a: u64, b: u64) -> u32 {
    (a ^ b).count_ones()
}

/// Parses two 16-hex-char SimHash strings and returns their Hamming distance.
#[allow(dead_code)]
pub fn hamming_distance_hex(a: &str, b: &str) -> Result<u32> {
    let left = u64::from_str_radix(a.trim(), 16)
        .with_context(|| format!("Invalid hex SimHash: {a}"))?;
    let right = u64::from_str_radix(b.trim(), 16)
        .with_context(|| format!("Invalid hex SimHash: {b}"))?;
    Ok(hamming_distance(left, right))
}

/// Reads the persisted embedding model lock from SQLite `db_meta`.
#[allow(dead_code)]
pub fn read_embedding_lock(conn: &Connection) -> Result<EmbeddingModelLock> {
    let get_meta = |key: &str| -> Result<String> {
        conn.query_row(
            "SELECT value FROM db_meta WHERE key = ?1",
            params![key],
            |row| row.get(0),
        )
        .with_context(|| format!("Missing db_meta key '{key}'"))
    };

    let model = get_meta("embedding_model")?;
    let version = get_meta("embedding_model_version")?;
    let dim_raw = get_meta("embedding_dim")?;
    let dim: usize = dim_raw
        .parse()
        .with_context(|| format!("Invalid embedding_dim in db_meta: '{dim_raw}'"))?;
    if dim == 0 {
        bail!("embedding_dim in db_meta must be > 0");
    }

    Ok(EmbeddingModelLock {
        model,
        version,
        dim,
    })
}

/// Refuses cross-model or mismatched-dimension similarity queries unless re-indexed.
#[allow(dead_code)]
pub fn verify_embedding_lock(
    lock: &EmbeddingModelLock,
    model: &str,
    version: &str,
    dim: usize,
) -> Result<()> {
    if lock.model != model || lock.version != version || lock.dim != dim {
        bail!(
            "Embedding model mismatch: DB is locked to {}@{} (dim={}), got {}@{} (dim={}). Re-index required before similarity queries.",
            lock.model,
            lock.version,
            lock.dim,
            model,
            version,
            dim
        );
    }
    Ok(())
}

/// Encodes an f32 embedding slice into little-endian bytes for SQLite `vector_blob`.
#[allow(dead_code)]
pub fn encode_embedding_f32_le(vec: &[f32]) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(vec.len() * 4);
    for &v in vec {
        bytes.extend_from_slice(&v.to_le_bytes());
    }
    bytes
}

/// Decodes little-endian bytes from SQLite `vector_blob` into an f32 embedding vector.
#[allow(dead_code)]
pub fn decode_embedding_f32_le(blob: &[u8]) -> Result<Vec<f32>> {
    if blob.len() % 4 != 0 {
        bail!("Invalid f32 vector_blob byte length: {}", blob.len());
    }
    let mut out = Vec::with_capacity(blob.len() / 4);
    for chunk in blob.chunks_exact(4) {
        out.push(f32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]));
    }
    Ok(out)
}

/// Computes cosine similarity in [-1.0, 1.0]. Errors on dimension mismatch or empty vectors.
#[allow(dead_code)]
pub fn cosine_similarity(a: &[f32], b: &[f32]) -> Result<f64> {
    if a.is_empty() || a.len() != b.len() {
        bail!(
            "Vector dimension mismatch for cosine similarity: {} vs {}",
            a.len(),
            b.len()
        );
    }
    let mut dot = 0.0f64;
    let mut norm_a = 0.0f64;
    let mut norm_b = 0.0f64;
    for (&x, &y) in a.iter().zip(b.iter()) {
        let xf = x as f64;
        let yf = y as f64;
        dot += xf * yf;
        norm_a += xf * xf;
        norm_b += yf * yf;
    }
    if norm_a == 0.0 || norm_b == 0.0 {
        return Ok(0.0);
    }
    Ok(dot / (norm_a.sqrt() * norm_b.sqrt()))
}

/// Matches a query embedding against all rows in `hadith_embeddings`, strictly checking
/// `db_meta` embedding model lock and refusing any cross-model stored vectors.
#[allow(dead_code)]
pub fn find_similar_hadiths(
    conn: &Connection,
    query_vec: &[f32],
    query_model: &str,
    query_version: &str,
    threshold: f64,
    limit: usize,
) -> Result<Vec<SimilarityMatch>> {
    let lock = read_embedding_lock(conn)?;
    verify_embedding_lock(&lock, query_model, query_version, query_vec.len())?;

    let mut stmt = conn.prepare(
        "SELECT hadith_id, embedding_model, embedding_model_version, embedding_dim, vector_blob
         FROM hadith_embeddings",
    )?;
    let rows = stmt.query_map([], |row| {
        Ok((
            row.get::<_, String>(0)?,
            row.get::<_, String>(1)?,
            row.get::<_, String>(2)?,
            row.get::<_, i64>(3)?,
            row.get::<_, Vec<u8>>(4)?,
        ))
    })?;

    let mut matches = Vec::new();
    for row in rows {
        let (hadith_id, model, version, dim_i64, blob) = row?;
        let dim = usize::try_from(dim_i64).context("Negative embedding_dim in DB")?;
        verify_embedding_lock(&lock, &model, &version, dim)?;
        let stored_vec = decode_embedding_f32_le(&blob)?;
        if stored_vec.len() != dim {
            bail!(
                "Stored embedding blob length mismatch for {hadith_id}: expected {dim}, got {}",
                stored_vec.len()
            );
        }
        let score = cosine_similarity(query_vec, &stored_vec)?;
        if score >= threshold {
            matches.push(SimilarityMatch {
                hadith_id,
                score,
                model,
                version,
                dim,
            });
        }
    }

    matches.sort_by(|a, b| {
        b.score
            .partial_cmp(&a.score)
            .unwrap_or(std::cmp::Ordering::Equal)
    });
    matches.truncate(limit);
    Ok(matches)
}
