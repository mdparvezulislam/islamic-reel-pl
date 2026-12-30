-- Migration 0001: Initial schema for islamic-reel-pl (hms)
-- Compatible with SQLite WAL mode + sqlx::migrate!() + sqlite-vec semantic dedupe metadata.

PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS db_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

INSERT OR IGNORE INTO db_meta (key, value, updated_at) VALUES
  ('schema_version', '1.0.0', datetime('now')),
  ('embedding_model', 'bge-m3', datetime('now')),
  ('embedding_model_version', 'f16-latest', datetime('now')),
  ('embedding_dim', '1024', datetime('now'));

CREATE TABLE IF NOT EXISTS books (
    id TEXT PRIMARY KEY,
    book_slug TEXT NOT NULL UNIQUE,
    book_name_bn TEXT NOT NULL,
    book_name_en TEXT,
    edition TEXT NOT NULL,
    pdf_file TEXT NOT NULL,
    pdf_mode TEXT NOT NULL DEFAULT 'unknown',
    total_pages INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hadiths (
    id TEXT PRIMARY KEY,
    book_slug TEXT NOT NULL,
    book_name_bn TEXT NOT NULL,
    book_name_en TEXT,
    edition TEXT NOT NULL,
    chapter_bn TEXT NOT NULL,
    hadith_number TEXT NOT NULL,
    narrator_bn TEXT NOT NULL,
    grade TEXT NOT NULL,
    grade_source TEXT NOT NULL,
    arabic_text TEXT NOT NULL,
    bangla_translation TEXT NOT NULL,
    source_pdf_file TEXT NOT NULL,
    source_pdf_page INTEGER NOT NULL CHECK(source_pdf_page >= 1),
    sha256_hash TEXT NOT NULL,
    simhash_hex TEXT,
    hijri_tags_json TEXT NOT NULL DEFAULT '[]',
    topic_tags_json TEXT NOT NULL DEFAULT '[]',
    verification_status TEXT NOT NULL DEFAULT 'RAW' CHECK(verification_status IN ('RAW', 'VERIFIED', 'LOCKED')),
    duplicate_of_id TEXT,
    similarity_score REAL,
    approved_by TEXT,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(book_slug, hadith_number)
);

CREATE INDEX IF NOT EXISTS idx_hadiths_sha256 ON hadiths(sha256_hash);
CREATE INDEX IF NOT EXISTS idx_hadiths_status ON hadiths(verification_status);

CREATE TABLE IF NOT EXISTS hadith_embeddings (
    hadith_id TEXT PRIMARY KEY REFERENCES hadiths(id) ON DELETE CASCADE,
    embedding_model TEXT NOT NULL,
    embedding_model_version TEXT NOT NULL,
    embedding_dim INTEGER NOT NULL,
    vector_blob BLOB NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pipeline_jobs (
    job_id TEXT NOT NULL,
    hadith_id TEXT NOT NULL REFERENCES hadiths(id),
    stage TEXT NOT NULL CHECK(stage IN ('ocr','dedupe','script','approval','voice','align','render','qa','bundle','publish')),
    status TEXT NOT NULL CHECK(status IN ('PENDING','RUNNING','SKIPPED_CACHE_HIT','COMPLETED','FAILED','CANCELLED')),
    stage_hash TEXT NOT NULL,
    upstream_hashes_json TEXT NOT NULL DEFAULT '{}',
    artifact_path TEXT,
    artifact_sha256 TEXT,
    resumable_checkpoint TEXT NOT NULL,
    eta_seconds INTEGER NOT NULL DEFAULT 0,
    peak_ram_mb REAL NOT NULL DEFAULT 0,
    error_message_redacted TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(job_id, stage)
);

CREATE INDEX IF NOT EXISTS idx_pipeline_jobs_stage_hash ON pipeline_jobs(stage_hash);

CREATE TABLE IF NOT EXISTS approvals (
    approval_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    hadith_id TEXT NOT NULL REFERENCES hadiths(id),
    channel TEXT NOT NULL CHECK(channel IN ('desktop_split_view','telegram_mobile')),
    decision TEXT NOT NULL CHECK(decision IN ('APPROVED','REJECTED','NEEDS_REVISION')),
    approver_id TEXT NOT NULL,
    hadith_snapshot_sha256 TEXT NOT NULL,
    script_snapshot_sha256 TEXT NOT NULL,
    qa_thumb_vault_path TEXT NOT NULL,
    note TEXT,
    decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS publish_attempts (
    idempotency_key TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PENDING','DISPATCHED','CONFIRMED','FAILED')),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_redacted TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS voice_profiles (
    profile_id TEXT PRIMARY KEY,
    schema_version TEXT NOT NULL DEFAULT '1.0.0',
    config_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS qa_reports (
    report_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    passed INTEGER NOT NULL CHECK(passed IN (0, 1)),
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pronunciation_lexicon (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL UNIQUE,
    spoken_bn TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'custom',
    pause_after_ms INTEGER NOT NULL DEFAULT 150
);
