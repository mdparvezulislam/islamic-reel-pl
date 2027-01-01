use crate::db::models::{
    ApprovalRecord, AudioTracksConfig, FilmTimeline, HadithInsert, HadithVerificationStatus,
    LayoutProfile, LexiconEntryInput, LocalizedAudioTrack, LockedReferenceBadge, PinnedComment, PlatformPublishMeta,
    PublishBridgeMeta, PublishBundle, PublishBundleAssets, PublishBundlePlatforms, QaReportRecord,
    SceneVfxParams, TimelineScene,
};
use crate::{db, dedupe, janitor, pipeline, planner, publisher_bridge, queue, security};
use chrono::{NaiveDate, Weekday};
use rusqlite::params;
use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

static TEST_COUNTER: AtomicU64 = AtomicU64::new(0);

struct TempWorkspace {
    root: PathBuf,
    data_dir: PathBuf,
    cache_dir: PathBuf,
}

impl TempWorkspace {
    fn new(label: &str) -> Self {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let seq = TEST_COUNTER.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "islamic_reel_pl_test_{label}_{}_{nanos}_{seq}",
            std::process::id()
        ));
        let data_dir = root.join("data");
        let cache_dir = root.join("cache");
        fs::create_dir_all(&data_dir).unwrap();
        fs::create_dir_all(&cache_dir).unwrap();
        Self {
            root,
            data_dir,
            cache_dir,
        }
    }

    fn init_db(&self) -> PathBuf {
        db::init_database(&self.data_dir, &self.cache_dir).unwrap()
    }
}

impl Drop for TempWorkspace {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

fn sample_hadith(id: &str, number: &str, grade_source: &str) -> HadithInsert {
    HadithInsert {
        id: id.to_string(),
        edition_id: Some("sahih-bukhari:ifb-bd".to_string()),
        book_slug: "sahih-bukhari".to_string(),
        book_name_bn: "সহীহ বুখারী".to_string(),
        book_name_en: Some("Sahih al-Bukhari".to_string()),
        edition: "Islamic Foundation BD".to_string(),
        chapter_bn: "ওহীর সূচনা".to_string(),
        hadith_number: number.to_string(),
        narrator_bn: "উমর ইবনুল খাত্তাব (রাঃ)".to_string(),
        grade: "সহীহ".to_string(),
        grade_source: grade_source.to_string(),
        arabic_text: "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ".to_string(),
        bangla_translation: "সকল কাজ নিয়তের উপর নির্ভরশীল।".to_string(),
        source_pdf_file: "bukhari_vol1.pdf".to_string(),
        source_pdf_page: 12,
        printed_page: Some("8".to_string()),
        bbox_json: Some(r#"{"x":32,"y":120,"w":510,"h":140}"#.to_string()),
        sha256_hash: None,
        simhash_hex: None,
        hijri_tags: vec!["muharram".to_string()],
        topic_tags: vec!["intention".to_string()],
        verification_status: Some(HadithVerificationStatus::VERIFIED),
    }
}

#[test]
fn sqlite_migration_creates_tables_and_embedding_meta() {
    let ws = TempWorkspace::new("migration");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();

    let lock = dedupe::read_embedding_lock(&conn).unwrap();
    assert_eq!(lock.model, "bge-m3");
    assert_eq!(lock.dim, 1024);

    let tables: i64 = conn
        .query_row(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN (
                'db_meta','books','hadiths','hadith_embeddings','pipeline_jobs',
                'approvals','publish_attempts','voice_profiles','qa_reports','pronunciation_lexicon'
            )",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(tables, 10);
}

#[test]
fn sqlite_backup_vacuum_into_and_integrity_check() {
    let ws = TempWorkspace::new("backup");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();
    db::insert_hadith(&conn, &sample_hadith("h-1", "1", "ইমাম বুখারী")).unwrap();
    drop(conn);

    db::wal_checkpoint_truncate(&db_path).unwrap();
    let backup_path = ws.data_dir.join("vault/backups/test_backup.db");
    let ok = db::backup_and_verify(&db_path, &backup_path).unwrap();
    assert!(ok, "Backup PRAGMA integrity_check must return ok");

    let restored = db::open_connection(&backup_path).unwrap();
    let rows = db::list_hadiths(&restored, None, None, None).unwrap();
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0].grade_source, "ইমাম বুখারী");
}

#[test]
fn hadith_unique_constraint_and_grade_source_required() {
    let ws = TempWorkspace::new("hadith_unique");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();

    // Missing grade_source must fail
    let missing = db::insert_hadith(&conn, &sample_hadith("h-bad", "99", "   "));
    assert!(missing.is_err(), "grade_source must be mandatory");

    // First insert succeeds
    db::insert_hadith(&conn, &sample_hadith("h-1", "1", "ইমাম বুখারী")).unwrap();

    // Duplicate (book_slug, hadith_number) must fail
    let dup = db::insert_hadith(&conn, &sample_hadith("h-2", "1", "ইমাম বুখারী"));
    assert!(dup.is_err(), "UNIQUE(book_slug, hadith_number) must reject duplicates");

    // Lexicon, approvals, QA reports CRUD smoke check
    let lex = db::upsert_lexicon_entry(
        &conn,
        &LexiconEntryInput {
            source: "সাল্লাল্লাহু আলাইহি ওয়াসাল্লাম".to_string(),
            spoken_bn: "সাল্লাল্লাহু আলাইহি ওয়া সাল্লাম".to_string(),
            category: "honorific".to_string(),
            pause_after_ms: 250,
        },
    )
    .unwrap();
    assert_eq!(lex.pause_after_ms, 250);
    assert_eq!(db::list_lexicon(&conn).unwrap().len(), 1);

    let approval = ApprovalRecord {
        schema_version: "1.0.0".to_string(),
        approval_id: "apr-1".to_string(),
        job_id: "job-1".to_string(),
        hadith_id: "h-1".to_string(),
        channel: "desktop_split_view".to_string(),
        decision: "APPROVED".to_string(),
        approver_id: "user-local".to_string(),
        hadith_snapshot_sha256: "a".repeat(64),
        script_snapshot_sha256: "b".repeat(64),
        qa_thumb_vault_path: "vault/approvals/job-1/qa_thumb.webp".to_string(),
        note: Some("Verified against PDF page 12".to_string()),
        decided_at: "2026-12-30T10:00:00Z".to_string(),
    };
    db::insert_approval(&conn, &approval).unwrap();
    assert_eq!(db::list_approvals_for_job(&conn, "job-1").unwrap().len(), 1);

    db::insert_qa_report(
        &conn,
        &QaReportRecord {
            schema_version: "1.0.0".to_string(),
            report_id: "qa-1".to_string(),
            job_id: "job-1".to_string(),
            passed: true,
            report_json: r#"{"passed":true}"#.to_string(),
            created_at: "2026-12-30T10:00:00Z".to_string(),
        },
    )
    .unwrap();
    assert_eq!(db::list_qa_reports_for_job(&conn, "job-1").unwrap().len(), 1);
    assert!(db::update_hadith_status(
        &conn,
        "h-1",
        HadithVerificationStatus::LOCKED,
        Some("user-local")
    )
    .unwrap());
}

#[test]
fn idempotency_key_duplicate_lock_and_outbox_bundle() {
    let ws = TempWorkspace::new("publish_lock");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();

    let key = pipeline::compute_idempotency_key("h-1", "angle-v1", "youtube_shorts+fb", "9x16");
    assert_eq!(key.len(), 64);

    let first = publisher_bridge::claim_publish_attempt(&conn, &key, "job-1", "youtube_shorts").unwrap();
    assert_eq!(first, publisher_bridge::PublishClaimResult::Claimed { attempt_count: 1 });

    // Immediate retry while PENDING must be blocked
    let second = publisher_bridge::claim_publish_attempt(&conn, &key, "job-1", "youtube_shorts").unwrap();
    assert_eq!(
        second,
        publisher_bridge::PublishClaimResult::DuplicateBlocked {
            existing_status: "PENDING".to_string(),
            attempt_count: 1
        }
    );

    // After CONFIRMED, duplicate post must remain blocked
    publisher_bridge::mark_publish_status(&conn, &key, "CONFIRMED", None).unwrap();
    let third = publisher_bridge::claim_publish_attempt(&conn, &key, "job-1", "youtube_shorts").unwrap();
    assert_eq!(
        third,
        publisher_bridge::PublishClaimResult::DuplicateBlocked {
            existing_status: "CONFIRMED".to_string(),
            attempt_count: 1
        }
    );

    // Failed attempt allows controlled retry with incremented attempt_count
    let key2 = pipeline::compute_idempotency_key("h-2", "angle-v1", "facebook", "9x16");
    publisher_bridge::claim_publish_attempt(&conn, &key2, "job-2", "facebook").unwrap();
    publisher_bridge::mark_publish_status(&conn, &key2, "FAILED", Some("timeout")).unwrap();
    let retry = publisher_bridge::claim_publish_attempt(&conn, &key2, "job-2", "facebook").unwrap();
    assert_eq!(retry, publisher_bridge::PublishClaimResult::RetryAllowed { attempt_count: 2 });

    let rec = publisher_bridge::get_publish_attempt(&conn, &key2).unwrap().unwrap();
    assert_eq!(rec.status, "PENDING");
    assert_eq!(rec.attempt_count, 2);

    // Outbox bundler writes vault/outbox/<job_id>/publish_meta.json
    let bundle = PublishBundle {
        schema_version: "1.1.0".to_string(),
        job_id: "job-1".to_string(),
        hadith_id: "h-1".to_string(),
        idempotency_key: key.clone(),
        outbox_dir: "vault/outbox/job-1".to_string(),
        approval_id: "apr-1".to_string(),
        hijri_tag: Some("muharram".to_string()),
        assets: PublishBundleAssets {
            video_9x16: "exports/v9x16.mp4".to_string(),
            video_16x9: "exports/v16x9.mp4".to_string(),
            thumbnail: "exports/thumb.webp".to_string(),
            quote_card: "exports/quote.png".to_string(),
            subtitles_bn: "exports/sub.vtt".to_string(),
            qa_thumb_vault_path: "vault/approvals/job-1/qa_thumb.webp".to_string(),
        },
        pinned_comment: PinnedComment {
            arabic_text: "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ".to_string(),
            reference_line_bn: "সহীহ বুখারী ১".to_string(),
            grade_source: "ইমাম বুখারী".to_string(),
            body_bn: "সহীহ (ইমাম বুখারী)".to_string(),
        },
        platforms: PublishBundlePlatforms {
            youtube_shorts: PlatformPublishMeta {
                title_bn: "নিয়তের গুরুত্ব".to_string(),
                description_bn: "সহীহ বুখারী ১".to_string(),
                hashtags: vec!["#Hadith".to_string()],
                scheduled_time_bd: None,
            },
            youtube_long: PlatformPublishMeta {
                title_bn: "নিয়তের গুরুত্ব".to_string(),
                description_bn: "সহীহ বুখারী ১".to_string(),
                hashtags: vec!["#Hadith".to_string()],
                scheduled_time_bd: None,
            },
            facebook: PlatformPublishMeta {
                title_bn: "নিয়তের গুরুত্ব".to_string(),
                description_bn: "সহীহ বুখারী ১".to_string(),
                hashtags: vec!["#Hadith".to_string()],
                scheduled_time_bd: None,
            },
            tiktok: None,
        },
        localized_audio_tracks: vec![LocalizedAudioTrack {
            lang: "en".to_string(),
            audio_path: "exports/audio_en.wav".to_string(),
            localized_title: "Importance of Intentions".to_string(),
            localized_description: "Sahih al-Bukhari 1 (verified translation track)".to_string(),
        }],
        bridge: PublishBridgeMeta {
            mode: "manual".to_string(),
            webhook_url: None,
            cli_command: None,
            dispatched: false,
            dispatched_at: None,
            last_error: None,
        },
        created_at: "2026-12-30T10:00:00Z".to_string(),
    };
    let meta_path = publisher_bridge::write_outbox_bundle(&ws.data_dir, &bundle).unwrap();
    assert!(meta_path.ends_with("vault/outbox/job-1/publish_meta.json"));
    assert!(meta_path.is_file());
    let roundtrip: PublishBundle =
        serde_json::from_str(&std::fs::read_to_string(&meta_path).unwrap()).unwrap();
    assert_eq!(roundtrip.localized_audio_tracks.len(), 1);
    assert_eq!(roundtrip.localized_audio_tracks[0].lang, "en");

    // Backwards compatibility: legacy v1.0.0 bundle JSON omitting `localized_audio_tracks` must deserialize cleanly.
    let mut legacy_val: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&meta_path).unwrap()).unwrap();
    legacy_val.as_object_mut().unwrap().remove("localized_audio_tracks");
    let legacy: PublishBundle = serde_json::from_value(legacy_val).unwrap();
    assert!(legacy.localized_audio_tracks.is_empty());

    // Telegram approval payload includes grade_source + qa_thumb.webp
    let tg = publisher_bridge::build_telegram_approval_payload(
        "12345",
        "job-1",
        "h-1",
        "সহীহ বুখারী ১",
        "সহীহ",
        "ইমাম বুখারী",
        "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ",
        "সকল কাজ নিয়তের উপর নির্ভরশীল।",
        "স্ক্রিপ্ট...",
        "vault/approvals/job-1/qa_thumb.webp",
    )
    .unwrap();
    assert_eq!(tg.grade_badge, "সহীহ (ইমাম বুখারী)");
    assert!(tg.caption_text.contains("ইমাম বুখারী"));
    assert_eq!(tg.qa_thumb_path, "vault/approvals/job-1/qa_thumb.webp");
}

#[test]
fn voice_only_stage_invalidation_and_cache_skip() {
    let ws = TempWorkspace::new("pipeline");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();
    db::insert_hadith(&conn, &sample_hadith("h-1", "1", "ইমাম বুখারী")).unwrap();

    let invalidated = pipeline::invalidate_from_stage("voice").unwrap();
    assert_eq!(
        invalidated,
        vec!["voice", "align", "render", "qa", "bundle", "publish"]
    );
    assert!(!invalidated.contains(&"ocr"));
    assert!(!invalidated.contains(&"script"));

    let mut upstream = BTreeMap::new();
    upstream.insert("ocr".to_string(), "1".repeat(64));
    let ocr_hash = pipeline::compute_stage_hash(&BTreeMap::new(), "{}", "1.0.0", "0.1.0");
    let voice_hash = pipeline::compute_stage_hash(&upstream, r#"{"voice":"male_alim"}"#, "1.0.0", "0.1.0");

    let ocr_art = pipeline::artifact_path_for(&ws.data_dir, "ocr", &ocr_hash, "json").unwrap();
    fs::create_dir_all(ocr_art.parent().unwrap()).unwrap();
    fs::write(&ocr_art, r#"{"ok":true}"#).unwrap();
    let ocr_sha = pipeline::file_sha256(&ocr_art).unwrap();

    pipeline::upsert_pipeline_job(
        &conn,
        &pipeline::PipelineJobRecord {
            job_id: "job-1".to_string(),
            hadith_id: "h-1".to_string(),
            stage: "ocr".to_string(),
            status: "COMPLETED".to_string(),
            stage_hash: ocr_hash.clone(),
            upstream_hashes: BTreeMap::new(),
            artifact_path: Some(ocr_art.to_string_lossy().to_string()),
            artifact_sha256: Some(ocr_sha),
            resumable_checkpoint: "ocr_done".to_string(),
            eta_seconds: 0,
            peak_ram_mb: 320.0,
            error_message_redacted: None,
            created_at: String::new(),
            updated_at: String::new(),
        },
    )
    .unwrap();
    pipeline::upsert_pipeline_job(
        &conn,
        &pipeline::PipelineJobRecord {
            job_id: "job-1".to_string(),
            hadith_id: "h-1".to_string(),
            stage: "voice".to_string(),
            status: "COMPLETED".to_string(),
            stage_hash: voice_hash.clone(),
            upstream_hashes: upstream,
            artifact_path: None,
            artifact_sha256: None,
            resumable_checkpoint: "voice_done".to_string(),
            eta_seconds: 0,
            peak_ram_mb: 180.0,
            error_message_redacted: None,
            created_at: String::new(),
            updated_at: String::new(),
        },
    )
    .unwrap();

    assert!(pipeline::should_skip_stage(&conn, &ocr_hash, &ocr_art).unwrap());

    pipeline::invalidate_job_stages_in_db(&conn, "job-1", "voice").unwrap();
    assert_eq!(
        pipeline::get_pipeline_job(&conn, "job-1", "ocr")
            .unwrap()
            .unwrap()
            .status,
        "COMPLETED"
    );
    assert_eq!(
        pipeline::get_pipeline_job(&conn, "job-1", "voice")
            .unwrap()
            .unwrap()
            .status,
        "PENDING"
    );
}

#[test]
fn simhash_hamming_distance_and_embedding_model_lock() {
    let text_a = "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ সকল কাজ নিয়তের উপর নির্ভরশীল।";
    let text_b = "انما الاعمال بالنيات সকল কাজ নিয়তের উপর নির্ভরশীল";
    let text_c = "অন্য একটি সম্পূর্ণ ভিন্ন হাদিস যেখানে দান ও সদকার গুরুত্ব বর্ণনা করা হয়েছে";

    assert_eq!(
        dedupe::normalized_sha256(text_a),
        dedupe::normalized_sha256(text_b)
    );
    let hash_a = dedupe::compute_simhash(text_a);
    let hash_b = dedupe::compute_simhash(text_b);
    let hash_c = dedupe::compute_simhash(text_c);
    assert_eq!(dedupe::hamming_distance(hash_a, hash_b), 0);
    assert!(dedupe::hamming_distance(hash_a, hash_c) > 0);
    assert_eq!(dedupe::simhash_hex(text_a).len(), 16);

    // Verify DB embedding model lock blocks cross-model comparisons
    let ws = TempWorkspace::new("dedupe_lock");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();
    db::insert_hadith(&conn, &sample_hadith("h-1", "1", "ইমাম বুখারী")).unwrap();

    // Update db_meta to dim=4 for lightweight unit test
    conn.execute(
        "UPDATE db_meta SET value = '4' WHERE key = 'embedding_dim'",
        [],
    )
    .unwrap();
    let blob = dedupe::encode_embedding_f32_le(&[1.0, 0.0, 0.0, 0.0]);
    conn.execute(
        "INSERT INTO hadith_embeddings (hadith_id, embedding_model, embedding_model_version, embedding_dim, vector_blob, created_at)
         VALUES (?1, 'bge-m3', 'f16-latest', 4, ?2, datetime('now'))",
        params!["h-1", blob],
    )
    .unwrap();

    let ok_matches =
        dedupe::find_similar_hadiths(&conn, &[0.99, 0.01, 0.0, 0.0], "bge-m3", "f16-latest", 0.9, 5)
            .unwrap();
    assert_eq!(ok_matches.len(), 1);
    assert_eq!(ok_matches[0].hadith_id, "h-1");

    // Cross-model query MUST fail
    let wrong_model = dedupe::find_similar_hadiths(
        &conn,
        &[1.0, 0.0, 0.0, 0.0],
        "multilingual-e5-small",
        "v1",
        0.5,
        5,
    );
    assert!(wrong_model.is_err());
}

#[test]
fn hijri_planner_and_visual_dna_rotation() {
    assert_eq!(
        planner::match_topics(Weekday::Fri, 3),
        vec!["jummah", "durood"]
    );
    assert_eq!(
        planner::match_topics(Weekday::Tue, 9),
        vec!["ramadan", "fasting", "charity"]
    );
    assert_eq!(
        planner::match_topics(Weekday::Mon, 1),
        vec!["muharram", "ashura"]
    );
    assert_eq!(
        planner::match_topics(Weekday::Wed, 4),
        vec!["akhlaq", "patience", "dhikr"]
    );

    assert_eq!(
        planner::next_visual_dna_mood(Some("fajr_blue_gold")),
        "maghrib_amber"
    );
    assert_eq!(
        planner::next_visual_dna_mood(Some("maghrib_amber")),
        "night_emerald"
    );
    assert_eq!(
        planner::next_visual_dna_mood(Some("night_emerald")),
        "fajr_blue_gold"
    );

    let seq = planner::rotate_visual_dna_moods(Some("fajr_blue_gold"), 4);
    assert_eq!(
        seq,
        vec![
            "maghrib_amber",
            "night_emerald",
            "fajr_blue_gold",
            "maghrib_amber"
        ]
    );

    let date = NaiveDate::from_ymd_opt(2026, 12, 25).unwrap(); // Friday
    let plan = planner::build_daily_plan(date, Some(3), Some("fajr_blue_gold"), 2);
    assert_eq!(plan.items.len(), 2);
    assert_eq!(plan.items[0].visual_dna_mood, "maghrib_amber");
    assert!(plan.items[0].topic_tags.contains(&"jummah".to_string()));
}

#[test]
fn launchd_plist_generation_and_validation() {
    let plist = queue::generate_launchd_plist(
        "/Users/dev/islamic-reel-pl",
        "/Users/dev/Library/Application Support/com.projuktilabs.islamic-reel-pl",
        2,
        30,
        3,
    )
    .unwrap();
    assert!(plist.contains("com.projuktilabs.islamic-reel-pl.daily"));
    assert!(plist.contains("scripts/hms.sh"));
    assert!(plist.contains("<string>run-daily</string>"));
    assert!(plist.contains("<string>--count</string>"));
    assert!(plist.contains("<string>3</string>"));
    assert!(plist.contains("<key>Hour</key>"));
    assert!(plist.contains("<integer>2</integer>"));
    assert!(plist.contains("<integer>30</integer>"));

    assert!(queue::generate_launchd_plist("/tmp", "/tmp", 24, 0, 1).is_err());
    assert!(queue::generate_launchd_plist("/tmp", "/tmp", 3, 60, 1).is_err());
    assert!(queue::generate_launchd_plist("/tmp", "/tmp", 3, 0, 0).is_err());
}

#[test]
fn janitor_lru_prune_protects_vault_and_archives_mp4() {
    let ws = TempWorkspace::new("janitor");
    let _db_path = ws.init_db();

    // Protected proof file in Tier-3 vault MUST survive
    let qa_thumb = ws.data_dir.join("vault/approvals/job-1/qa_thumb.webp");
    fs::create_dir_all(qa_thumb.parent().unwrap()).unwrap();
    fs::write(&qa_thumb, vec![1u8; 64]).unwrap();

    // Create cache files exceeding cap
    let p1 = ws.cache_dir.join("previews/a.mp4");
    let p2 = ws.cache_dir.join("previews/b.mp4");
    fs::write(&p1, vec![2u8; 600]).unwrap();
    std::thread::sleep(std::time::Duration::from_millis(15));
    fs::write(&p2, vec![3u8; 600]).unwrap();

    let report = janitor::prune_cache_lru(&ws.cache_dir, 700, 365).unwrap();
    assert_eq!(report.removed_files, 1);
    assert!(report.remaining_cache_bytes <= 700);
    assert!(qa_thumb.is_file(), "Tier-3 vault qa_thumb.webp must NEVER be deleted");

    // Refuse pruning vault path directly
    assert!(janitor::prune_cache_lru(&ws.data_dir.join("vault"), 0, 0).is_err());

    // Archive .mp4 exports while retaining project.json
    let mp4 = ws.data_dir.join("vault/exports/job-1/reel_9x16.mp4");
    let proj_json = ws.data_dir.join("vault/projects/job-1/project.json");
    fs::create_dir_all(mp4.parent().unwrap()).unwrap();
    fs::create_dir_all(proj_json.parent().unwrap()).unwrap();
    fs::write(&mp4, vec![9u8; 128]).unwrap();
    fs::write(&proj_json, r#"{"job_id":"job-1"}"#).unwrap();

    let ext = ws.root.join("external_ssd");
    let archived = janitor::archive_exports_to_external_ssd(&ws.data_dir, &ext).unwrap();
    assert_eq!(archived.copied_mp4_count, 1);
    assert_eq!(archived.retained_project_manifests, 1);
    assert!(ext
        .join("islamic-reel-pl-exports/job-1/reel_9x16.mp4")
        .is_file());
    assert!(proj_json.is_file());
}

#[test]
fn secret_redaction_strips_telegram_and_webhook_secrets() {
    std::env::set_var("TELEGRAM_BOT_TOKEN", "123456:TEST_TELEGRAM_TOKEN_XYZ");
    let out = security::redact_secrets("Telegram sendPhoto failed: 123456:TEST_TELEGRAM_TOKEN_XYZ");
    assert!(!out.contains("TEST_TELEGRAM_TOKEN_XYZ"));
    assert!(out.contains("[REDACTED:TELEGRAM_BOT_TOKEN]"));
    std::env::remove_var("TELEGRAM_BOT_TOKEN");
}

#[test]
fn contract_models_match_json_schemas_and_require_grade_source() {
    let badge = LockedReferenceBadge {
        book_name_bn: "রিয়াদুস সালেহীন".to_string(),
        hadith_number: "21".to_string(),
        grade: "সহীহ".to_string(),
        grade_source: "ইমাম বুখারী ও মুসলিম".to_string(),
        narrator_bn: Some("কা'ব ইবনে মালিক (রাঃ)".to_string()),
        source_pdf_file: "168_riyadus_saleheen_1-4.pdf".to_string(),
        source_pdf_page: 45,
        db_locked: true,
    };
    assert!(badge.validate().is_ok());

    let mut missing_source = badge.clone();
    missing_source.grade_source = "   ".to_string();
    assert!(missing_source.validate().is_err(), "grade_source must be required");

    let timeline = FilmTimeline {
        schema_version: "1.0.0".to_string(),
        project_id: "proj-rs-21".to_string(),
        hadith_id: "rs-21".to_string(),
        aspect_ratio: "9:16".to_string(),
        fps: 30,
        total_duration_sec: 18.0,
        visual_dna_mood: "fajr_blue_gold".to_string(),
        locked_reference_badge: badge,
        scenes: vec![TimelineScene {
            id: "s1".to_string(),
            seed: 42,
            scene_preset_id: "rehal_book".to_string(),
            beat_role: "hook".to_string(),
            start_sec: 0.0,
            end_sec: 5.0,
            camera_preset: "slow_push_in".to_string(),
            transition: Some("crossfade".to_string()),
            vfx_params: SceneVfxParams {
                god_rays_intensity: 1.1,
                dust_density: 0.7,
                bloom_intensity: 0.45,
                dof_enabled: true,
            },
            caption_bn: "সত্যবাদিতার পুরস্কার".to_string(),
            arabic_overlay: None,
        }],
        word_timings_ref: "artifacts/align/abc.json".to_string(),
        audio_tracks: AudioTracksConfig {
            narration_path: "artifacts/voice/master.wav".to_string(),
            voice_profile_id: Some("alim_deep".to_string()),
            ambience_path: None,
            ambience_gain_db: -24.0,
            ambience_crossfade_sec: Some(2.0),
            target_lufs: -14.0,
            true_peak_dbtp: -1.0,
            pre_lesson_silence_sec: 0.4,
        },
        layout_profile: LayoutProfile {
            width: 1080,
            height: 1920,
            safe_top_px: 160,
            safe_bottom_px: 340,
            safe_side_px: 64,
        },
    };
    let json = serde_json::to_string(&timeline).unwrap();
    let roundtrip: FilmTimeline = serde_json::from_str(&json).unwrap();
    assert_eq!(roundtrip, timeline);
    assert!(json.contains("\"seed\":42"));
    assert!(json.contains("\"grade_source\""));
    assert!(json.contains("\"word_timings_ref\""));
}

#[test]
fn edition_scoped_unique_and_reference_clusters() {
    let ws = TempWorkspace::new("edition_unique");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();

    let mut ed1 = sample_hadith("rs-ed1-21", "21", "ইমাম বুখারী ও মুসলিম");
    ed1.book_slug = "riyadus-saleheen".to_string();
    ed1.edition_id = Some("rs:tawheed-2014".to_string());
    ed1.source_pdf_file = "168_riyadus_saleheen_1-4.pdf".to_string();
    ed1.source_pdf_page = 45;
    db::insert_hadith(&conn, &ed1).unwrap();

    // Different edition of same book MAY contain Hadith #21
    let mut ed2 = ed1.clone();
    ed2.id = "rs-ed2-21".to_string();
    ed2.edition_id = Some("rs:islamic-foundation-2020".to_string());
    db::insert_hadith(&conn, &ed2).unwrap();

    // Duplicate within SAME edition_id MUST fail
    let mut dup_same_ed = ed1.clone();
    dup_same_ed.id = "rs-ed1-21-dup".to_string();
    assert!(db::insert_hadith(&conn, &dup_same_ed).is_err());

    // Reference cluster links cross-edition narrations
    db::link_hadith_reference(&conn, "cluster-rs-21", "rs-ed1-21", "primary", Some(1.0)).unwrap();
    db::link_hadith_reference(&conn, "cluster-rs-21", "rs-ed2-21", "cross_edition", Some(0.99)).unwrap();
    let count: i64 = conn
        .query_row(
            "SELECT COUNT(*) FROM hadith_references WHERE cluster_id = 'cluster-rs-21'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(count, 2);

    // Persistent settings round-trip
    db::set_setting(&conn, "ui_theme", "light").unwrap();
    let all = db::list_settings(&conn).unwrap();
    assert_eq!(all.get("ui_theme").map(String::as_str), Some("light"));
}

#[tokio::test]
async fn heavy_job_scheduler_reports_active_job_while_locked_and_db_lease_recovers() {
    let scheduler = queue::HeavyJobScheduler::new();
    assert_eq!(scheduler.active_job(), None);
    {
        let _guard = scheduler.acquire("render:rs-21").await;
        // REGRESSION TEST: previously try_lock() returned None while held!
        assert_eq!(scheduler.active_job().as_deref(), Some("render:rs-21"));
    }
    assert_eq!(scheduler.active_job(), None);

    let ws = TempWorkspace::new("job_lease");
    let db_path = ws.init_db();
    let conn = db::open_connection(&db_path).unwrap();

    queue::acquire_db_lease(&conn, "m1_heavy_job", 111, "ollama:qwen3.5", 60, 1000).unwrap();
    // Another PID blocked while active
    assert!(queue::acquire_db_lease(&conn, "m1_heavy_job", 222, "render", 60, 1010).is_err());
    // Heartbeat extends expiry
    assert!(queue::heartbeat_db_lease(&conn, "m1_heavy_job", 111, 120, 1050).unwrap());
    // Still blocked at 1160 because heartbeat extended to 1170
    assert!(queue::acquire_db_lease(&conn, "m1_heavy_job", 222, "render", 60, 1160).is_err());
    // Expired crash recovery allows PID 222 to take over cleanly at 1175
    let taken = queue::acquire_db_lease(&conn, "m1_heavy_job", 222, "render", 60, 1175).unwrap();
    assert_eq!(taken.owner_pid, 222);
    assert!(queue::release_db_lease(&conn, "m1_heavy_job", 222).unwrap());
}
