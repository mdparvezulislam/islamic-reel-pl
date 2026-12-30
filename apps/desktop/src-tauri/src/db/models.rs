// Rust serde contracts mirroring packages/shared-types/schemas/*.schema.json
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub enum HadithVerificationStatus {
    RAW,
    VERIFIED,
    LOCKED,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HadithRecord {
    pub id: String,
    pub book_slug: String,
    pub book_name_bn: String,
    pub book_name_en: Option<String>,
    pub edition: String,
    pub chapter_bn: String,
    pub hadith_number: String,
    pub narrator_bn: String,
    pub grade: String,
    pub arabic_text: String,
    pub bangla_translation: String,
    pub source_pdf_file: String,
    pub source_pdf_page: i64,
    pub sha256_hash: String,
    pub simhash_hex: Option<String>,
    pub hijri_tags: Vec<String>,
    pub topic_tags: Vec<String>,
    pub status: HadithVerificationStatus,
    pub duplicate_of_id: Option<String>,
    pub similarity_score: Option<f64>,
    pub approved_by: Option<String>,
    pub approved_at: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LockedReferenceBadge {
    pub book_name_bn: String,
    pub hadith_number: String,
    pub grade: String,
    pub narrator_bn: Option<String>,
    pub source_pdf_file: String,
    pub source_pdf_page: i64,
    pub db_locked: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SceneVfxParams {
    pub god_rays_intensity: f64,
    pub dust_density: f64,
    pub bloom_intensity: f64,
    pub dof_enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TimelineScene {
    pub id: String,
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

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WordTiming {
    pub word: String,
    pub start_sec: f64,
    pub end_sec: f64,
    pub confidence: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AudioTracksConfig {
    pub narration_path: String,
    pub voice_adapter: Option<String>,
    pub ambience_path: Option<String>,
    pub ambience_gain_db: f64,
    pub target_lufs: f64,
    pub paragraph_pause_sec: Option<f64>,
    pub chunk_gap_sec: Option<f64>,
    pub pre_lesson_silence_sec: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LayoutProfile {
    pub width: i32,
    pub height: i32,
    pub safe_top_px: i32,
    pub safe_bottom_px: i32,
    pub safe_side_px: i32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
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
    pub word_timings: Vec<WordTiming>,
    pub audio_tracks: AudioTracksConfig,
    pub layout_profile: LayoutProfile,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PlatformPublishMeta {
    pub title_bn: String,
    pub description_bn: String,
    pub hashtags: Vec<String>,
    pub scheduled_time_bd: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PublishBundleAssets {
    pub video_9x16: String,
    pub video_16x9: String,
    pub thumbnail: String,
    pub quote_card: String,
    pub subtitles_bn: String,
    pub qa_contact_sheet: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PinnedComment {
    pub arabic_text: String,
    pub reference_line_bn: String,
    pub body_bn: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PublishBridgeMeta {
    pub mode: String,
    pub webhook_url: Option<String>,
    pub cli_command: Option<String>,
    pub dispatched: bool,
    pub dispatched_at: Option<String>,
    pub last_error: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PublishBundle {
    pub schema_version: String,
    pub job_id: String,
    pub hadith_id: String,
    pub outbox_dir: String,
    pub hijri_tag: Option<String>,
    pub approval_status: String,
    pub assets: PublishBundleAssets,
    pub pinned_comment: PinnedComment,
    pub bridge: PublishBridgeMeta,
    pub created_at: String,
}
