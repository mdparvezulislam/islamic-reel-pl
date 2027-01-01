// Rust serde contracts strictly matching packages/shared-types/schemas/*.schema.json
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub enum HadithVerificationStatus {
    RAW,
    VERIFIED,
    LOCKED,
}

impl HadithVerificationStatus {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::RAW => "RAW",
            Self::VERIFIED => "VERIFIED",
            Self::LOCKED => "LOCKED",
        }
    }

    pub fn from_db(value: &str) -> Option<Self> {
        match value {
            "RAW" => Some(Self::RAW),
            "VERIFIED" => Some(Self::VERIFIED),
            "LOCKED" => Some(Self::LOCKED),
            _ => None,
        }
    }
}

/// Strictly mirrors `hadith_record.schema.json` (v1.0.0) plus edition_id/printed_page/bbox_json provenance.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct HadithRecord {
    pub schema_version: String,
    pub id: String,
    pub edition_id: String,
    pub book_slug: String,
    pub book_name_bn: String,
    pub book_name_en: Option<String>,
    pub edition: String,
    pub chapter_bn: String,
    pub hadith_number: String,
    pub narrator_bn: String,
    pub grade: String,
    pub grade_source: String,
    pub arabic_text: String,
    pub bangla_translation: String,
    pub source_pdf_file: String,
    pub source_pdf_page: i64,
    pub printed_page: Option<String>,
    pub bbox_json: Option<String>,
    pub sha256_hash: String,
    pub simhash_hex: Option<String>,
    pub hijri_tags: Vec<String>,
    pub topic_tags: Vec<String>,
    pub verification_status: HadithVerificationStatus,
    pub duplicate_of_id: Option<String>,
    pub similarity_score: Option<f64>,
    pub approved_by: Option<String>,
    pub approved_at: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HadithInsert {
    pub id: String,
    pub edition_id: Option<String>,
    pub book_slug: String,
    pub book_name_bn: String,
    pub book_name_en: Option<String>,
    pub edition: String,
    pub chapter_bn: String,
    pub hadith_number: String,
    pub narrator_bn: String,
    pub grade: String,
    pub grade_source: String,
    pub arabic_text: String,
    pub bangla_translation: String,
    pub source_pdf_file: String,
    pub source_pdf_page: i64,
    pub printed_page: Option<String>,
    pub bbox_json: Option<String>,
    pub sha256_hash: Option<String>,
    pub simhash_hex: Option<String>,
    #[serde(default)]
    pub hijri_tags: Vec<String>,
    #[serde(default)]
    pub topic_tags: Vec<String>,
    pub verification_status: Option<HadithVerificationStatus>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LexiconEntry {
    pub id: i64,
    pub source: String,
    pub spoken_bn: String,
    pub category: String,
    pub pause_after_ms: i64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LexiconEntryInput {
    pub source: String,
    pub spoken_bn: String,
    #[serde(default = "default_lexicon_category")]
    pub category: String,
    #[serde(default = "default_pause_after_ms")]
    pub pause_after_ms: i64,
}

fn default_lexicon_category() -> String {
    "custom".to_string()
}

fn default_pause_after_ms() -> i64 {
    150
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct ApprovalRecord {
    pub schema_version: String,
    pub approval_id: String,
    pub job_id: String,
    pub hadith_id: String,
    pub channel: String,
    pub decision: String,
    pub approver_id: String,
    pub hadith_snapshot_sha256: String,
    pub script_snapshot_sha256: String,
    pub qa_thumb_vault_path: String,
    pub note: Option<String>,
    pub decided_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct QaReportRecord {
    pub schema_version: String,
    pub report_id: String,
    pub job_id: String,
    pub passed: bool,
    pub report_json: String,
    pub created_at: String,
}

/// Strictly mirrors `film_timeline.schema.json` -> `locked_reference_badge`.
/// `grade_source` is REQUIRED (never bare grade without scholarly attribution).
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct LockedReferenceBadge {
    pub book_name_bn: String,
    pub hadith_number: String,
    pub grade: String,
    pub grade_source: String,
    pub narrator_bn: Option<String>,
    pub source_pdf_file: String,
    pub source_pdf_page: i64,
    pub db_locked: bool,
}

impl LockedReferenceBadge {
    pub fn validate(&self) -> Result<(), &'static str> {
        if self.grade_source.trim().is_empty() {
            return Err("grade_source is mandatory on LockedReferenceBadge");
        }
        if !self.db_locked {
            return Err("db_locked must be true on LockedReferenceBadge");
        }
        if self.source_pdf_page < 1 {
            return Err("source_pdf_page must be >= 1");
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct SceneVfxParams {
    pub god_rays_intensity: f64,
    pub dust_density: f64,
    pub bloom_intensity: f64,
    pub dof_enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct TimelineScene {
    pub id: String,
    pub seed: u64,
    pub scene_preset_id: String,
    pub beat_role: String,
    pub start_sec: f64,
    pub end_sec: f64,
    pub camera_preset: String,
    pub transition: Option<String>,
    pub vfx_params: SceneVfxParams,
    pub caption_bn: String,
    pub arabic_overlay: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct AudioTracksConfig {
    pub narration_path: String,
    pub voice_profile_id: Option<String>,
    pub ambience_path: Option<String>,
    pub ambience_gain_db: f64,
    pub ambience_crossfade_sec: Option<f64>,
    pub target_lufs: f64,
    pub true_peak_dbtp: f64,
    pub pre_lesson_silence_sec: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct LayoutProfile {
    pub width: i32,
    pub height: i32,
    pub safe_top_px: i32,
    pub safe_bottom_px: i32,
    pub safe_side_px: i32,
}

/// Strictly mirrors `film_timeline.schema.json` (v1.0.0).
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct FilmTimeline {
    pub schema_version: String,
    pub project_id: String,
    pub hadith_id: String,
    pub aspect_ratio: String,
    pub fps: i32,
    pub total_duration_sec: f64,
    pub visual_dna_mood: String,
    pub locked_reference_badge: LockedReferenceBadge,
    pub scenes: Vec<TimelineScene>,
    pub word_timings_ref: String,
    pub audio_tracks: AudioTracksConfig,
    pub layout_profile: LayoutProfile,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct PlatformPublishMeta {
    pub title_bn: String,
    pub description_bn: String,
    pub hashtags: Vec<String>,
    pub scheduled_time_bd: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct PublishBundlePlatforms {
    pub youtube_shorts: PlatformPublishMeta,
    pub youtube_long: PlatformPublishMeta,
    pub facebook: PlatformPublishMeta,
    pub tiktok: Option<PlatformPublishMeta>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct PublishBundleAssets {
    pub video_9x16: String,
    pub video_16x9: String,
    pub thumbnail: String,
    pub quote_card: String,
    pub subtitles_bn: String,
    pub qa_thumb_vault_path: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct PinnedComment {
    pub arabic_text: String,
    pub reference_line_bn: String,
    pub grade_source: String,
    pub body_bn: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct PublishBridgeMeta {
    pub mode: String,
    pub webhook_url: Option<String>,
    pub cli_command: Option<String>,
    pub dispatched: bool,
    pub dispatched_at: Option<String>,
    pub last_error: Option<String>,
}

/// Optional extra-language audio track reusing the exact same rendered video frames.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct LocalizedAudioTrack {
    pub lang: String,
    pub audio_path: String,
    pub localized_title: String,
    pub localized_description: String,
}

/// Strictly mirrors `publish_bundle.schema.json` (v1.1.0).
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct PublishBundle {
    pub schema_version: String,
    pub job_id: String,
    pub hadith_id: String,
    pub idempotency_key: String,
    pub outbox_dir: String,
    pub approval_id: String,
    pub hijri_tag: Option<String>,
    pub assets: PublishBundleAssets,
    pub pinned_comment: PinnedComment,
    pub platforms: PublishBundlePlatforms,
    #[serde(default)]
    pub localized_audio_tracks: Vec<LocalizedAudioTrack>,
    pub bridge: PublishBridgeMeta,
    pub created_at: String,
}
