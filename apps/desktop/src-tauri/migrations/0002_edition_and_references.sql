-- Migration 0002: Edition-scoped uniqueness, Hadith reference clusters, PDF provenance
-- (printed_page, bbox_json), durable DB job leases (heartbeat + crash recovery), and app_settings.
-- Note: semantic cosine similarity currently runs in-process in Rust over `hadith_embeddings` BLOBs.
--       We do NOT claim the `sqlite-vec` C extension is loaded until that crate is compiled in.

PRAGMA foreign_keys = OFF;

CREATE TABLE IF NOT EXISTS editions (
    edition_id TEXT PRIMARY KEY,
    book_slug TEXT NOT NULL,
    book_name_bn TEXT NOT NULL,
    book_name_en TEXT,
    publisher TEXT,
    edition_label TEXT NOT NULL,
    source_pdf_file TEXT NOT NULL,
    total_pages INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

-- Seed default edition row from any existing books rows
INSERT OR IGNORE INTO editions (edition_id, book_slug, book_name_bn, book_name_en, edition_label, source_pdf_file, total_pages, created_at)
SELECT id, book_slug, book_name_bn, book_name_en, edition, pdf_file, total_pages, created_at FROM books;

-- Recreate hadiths with edition_id-scoped uniqueness + printed_page + bbox_json
CREATE TABLE IF NOT EXISTS hadiths_v2 (
    id TEXT PRIMARY KEY,
    edition_id TEXT NOT NULL,
    book_slug TEXT NOT NULL,
    book_name_bn TEXT NOT NULL,
    book_name_en TEXT,
    edition TEXT NOT NULL,
    chapter_bn TEXT NOT NULL,
    hadith_number TEXT NOT NULL,
    narrator_bn TEXT NOT NULL,
    grade TEXT NOT NULL,
    grade_source TEXT NOT NULL CHECK(length(trim(grade_source)) > 0),
    arabic_text TEXT NOT NULL,
    bangla_translation TEXT NOT NULL,
    source_pdf_file TEXT NOT NULL,
    source_pdf_page INTEGER NOT NULL CHECK(source_pdf_page >= 1),
    printed_page TEXT,
    bbox_json TEXT,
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
    UNIQUE(edition_id, hadith_number)
);

INSERT OR IGNORE INTO hadiths_v2 (
    id, edition_id, book_slug, book_name_bn, book_name_en, edition, chapter_bn,
    hadith_number, narrator_bn, grade, grade_source, arabic_text, bangla_translation,
    source_pdf_file, source_pdf_page, printed_page, bbox_json, sha256_hash, simhash_hex,
    hijri_tags_json, topic_tags_json, verification_status, duplicate_of_id,
    similarity_score, approved_by, approved_at, created_at, updated_at
)
SELECT
    id, book_slug || ':' || edition, book_slug, book_name_bn, book_name_en, edition, chapter_bn,
    hadith_number, narrator_bn, grade, grade_source, arabic_text, bangla_translation,
    source_pdf_file, source_pdf_page, NULL, NULL, sha256_hash, simhash_hex,
    hijri_tags_json, topic_tags_json, verification_status, duplicate_of_id,
    similarity_score, approved_by, approved_at, created_at, updated_at
FROM hadiths;

DROP TABLE hadiths;
ALTER TABLE hadiths_v2 RENAME TO hadiths;

CREATE INDEX IF NOT EXISTS idx_hadiths_sha256 ON hadiths(sha256_hash);
CREATE INDEX IF NOT EXISTS idx_hadiths_status ON hadiths(verification_status);
CREATE INDEX IF NOT EXISTS idx_hadiths_edition ON hadiths(edition_id);

-- Cross-book / cross-edition Hadith reference cluster table
CREATE TABLE IF NOT EXISTS hadith_references (
    cluster_id TEXT NOT NULL,
    hadith_id TEXT NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
    relation_type TEXT NOT NULL CHECK(relation_type IN ('primary', 'parallel', 'cross_edition', 'summary')),
    similarity_score REAL,
    verified_by_human INTEGER NOT NULL DEFAULT 0 CHECK(verified_by_human IN (0, 1)),
    created_at TEXT NOT NULL,
    PRIMARY KEY(cluster_id, hadith_id)
);

-- Durable DB lease table for HeavyJobScheduler (heartbeat + crash recovery)
CREATE TABLE IF NOT EXISTS job_leases (
    resource_key TEXT PRIMARY KEY,
    owner_pid INTEGER NOT NULL,
    job_label TEXT NOT NULL,
    acquired_at TEXT NOT NULL,
    heartbeat_at TEXT NOT NULL,
    expires_at_epoch_sec INTEGER NOT NULL
);

-- Persistent desktop app settings (no secrets logged)
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

PRAGMA foreign_keys = ON;
