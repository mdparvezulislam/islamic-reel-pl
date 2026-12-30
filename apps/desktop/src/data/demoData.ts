import type {
  FilmTimeline,
  HadithRecord,
  LocalModelEntry,
  PipelineJob,
  VoiceProfile,
} from "@islamic-reel-pl/shared-types";
import type { ScenePresetId } from "@islamic-reel-pl/scene-library";

export type PdfMode = "text_unicode" | "scanned" | "mixed_bijoy";

export interface BookLibraryEntry {
  id: string;
  slug: string;
  title_bn: string;
  title_en: string;
  edition: string;
  publisher: string;
  pages: number;
  pdf_mode: PdfMode;
  ocr_status: "READY" | "NEEDS_OCR" | "QUEUED";
  imported_at: string;
  file_name: string;
  is_demo: true;
}

export interface PlannerQueueItem {
  id: string;
  hadith_id: string;
  hadith_number: string;
  book_name_bn: string;
  grade: string;
  grade_source: string;
  hijri_slot: string;
  occasion_tag: "Jummah" | "Ramadan" | "Daily Reminder" | "Fajr Reflection";
  topic_bn: string;
  suggested_mood: FilmTimeline["visual_dna_mood"];
  similarity_check: {
    sha256_match: boolean;
    simhash_distance: number;
    bge_m3_cosine: number;
    warning?: string;
  };
  scheduled_date: string;
  status: "QUEUED" | "WARNING" | "READY";
}

export interface SceneCatalogItem {
  id: string;
  preset_id: ScenePresetId;
  title_en: string;
  title_bn: string;
  symbolic_note: string;
  default_mood: FilmTimeline["visual_dna_mood"];
  default_camera: FilmTimeline["scenes"][number]["camera_preset"];
  default_seed: number;
  estimated_triangles: number;
  ethics_checked: true;
}

export interface SubtitleCue {
  id: string;
  start_ms: number;
  end_ms: number;
  text_bn: string;
  beat_role: FilmTimeline["scenes"][number]["beat_role"];
  shifted_pause_ms?: number;
}

export interface ScorecardItem {
  id: string;
  title: string;
  target: string;
  threshold: string;
  status: "PENDING" | "PASS" | "FAIL";
  measured: string;
}

export const PHASE0_SCORECARD: ScorecardItem[] = [
  {
    id: "0A",
    title: "Bangla Alim TTS Shootout",
    target: "gemini-3.8-flash-tts, eleven_v3, edge-tts, banglabox",
    threshold: "WER ≤ 12%, 0 garbled honorifics",
    status: "PENDING",
    measured: "Awaiting live API keys (.env.local)",
  },
  {
    id: "0B",
    title: "Whisper BN Alignment",
    target: "mozilla-ai/whisper-large-v3-turbo-bn",
    threshold: "Median ≤ 80ms, p95 ≤ 150ms",
    status: "PENDING",
    measured: "+400ms shift PASS; model pending",
  },
  {
    id: "0C",
    title: "WebGL → stdin → VideoToolbox",
    target: "1080×1920 deterministic HUD pipe",
    threshold: "0 clips, SHA-256 match, ≥ 8 fps",
    status: "PASS",
    measured: "14.99 fps · 20/20 hash · 0 PNGs",
  },
  {
    id: "0D",
    title: "M1 8GB Peak RAM & Unload",
    target: "qwen3.5:4b (keep_alive=0s) verified",
    threshold: "Peak ≤ 5.2 GB, Ollama < 100 MB",
    status: "PASS",
    measured: "Unloaded in 3s · 0 MB idle (bge-m3 pending)",
  },
  {
    id: "0E",
    title: "Bangla/Arabic + Bijoy OCR",
    target: "Unicode, Scanned & SutonnyMJ PDFs",
    threshold: "CER ≤ 3%, 100% page link",
    status: "PENDING",
    measured: "Awaiting PDF in vault/books_pdf/",
  },
];

export const INITIAL_BOOKS: BookLibraryEntry[] = [
  {
    id: "book-demo-01",
    slug: "riyad-us-salihin-demo",
    title_bn: "রিয়াদুস সালেহীন (ডেমো প্লেসহোল্ডার)",
    title_en: "Riyad-us-Salihin (Sample Slot)",
    edition: "Demo Preview Slot · Import Real PDF",
    publisher: "Local Vault Slot",
    pages: 642,
    pdf_mode: "text_unicode",
    ocr_status: "READY",
    imported_at: "2026-01-10",
    file_name: "demo_riyad_unicode.pdf",
    is_demo: true,
  },
  {
    id: "book-demo-02",
    slug: "bukhari-bangla-demo",
    title_bn: "সহীহ বুখারী বাংলা (ডেমো প্লেসহোল্ডার)",
    title_en: "Sahih al-Bukhari Bangla (Sample Slot)",
    edition: "Demo Preview Slot · Import Real PDF",
    publisher: "Local Vault Slot",
    pages: 814,
    pdf_mode: "scanned",
    ocr_status: "NEEDS_OCR",
    imported_at: "2026-01-14",
    file_name: "demo_bukhari_scan.pdf",
    is_demo: true,
  },
  {
    id: "book-demo-03",
    slug: "mishkat-bijoy-demo",
    title_bn: "মিশকাতুল মাসাবীহ (ডেমো প্লেসহোল্ডার)",
    title_en: "Mishkat al-Masabih (Sample Slot)",
    edition: "Demo Preview Slot · Bijoy Conversion",
    publisher: "Local Vault Slot",
    pages: 528,
    pdf_mode: "mixed_bijoy",
    ocr_status: "QUEUED",
    imported_at: "2026-01-19",
    file_name: "demo_mishkat_bijoy.pdf",
    is_demo: true,
  },
];

// Clearly marked structural DEMO PREVIEW placeholders — NOT masquerading as verified authentic DB records.
export const INITIAL_DEMO_HADITHS: Array<HadithRecord & { is_demo: true }> = Array.from(
  { length: 48 },
  (_, index) => {
    const num = index + 1;
    const bookPool = [
      {
        slug: "bukhari-bangla-demo",
        name_bn: "ডেমো গ্রন্থ — বুখারী স্লট",
        name_en: "Demo Slot — Bukhari",
        grade: "সহীহ" as const,
        grade_source: "ইমাম বুখারী (DEMO)",
      },
      {
        slug: "riyad-us-salihin-demo",
        name_bn: "ডেমো গ্রন্থ — রিয়াদুস সালেহীন স্লট",
        name_en: "Demo Slot — Riyad",
        grade: "মুত্তাফাকুন আলাইহি" as const,
        grade_source: "বুখারী ও মুসলিম (DEMO)",
      },
      {
        slug: "mishkat-bijoy-demo",
        name_bn: "ডেমো গ্রন্থ — মিশকাত স্লট",
        name_en: "Demo Slot — Mishkat",
        grade: "হাসান" as const,
        grade_source: "শাইখ আল-আলবানী (DEMO)",
      },
    ];
    const chapters = [
      "অধ্যায়: নিয়্যত ও ইখলাস (ডেমো)",
      "অধ্যায়: সময় ও উত্তম আমল (ডেমো)",
      "অধ্যায়: চরিত্র ও নম্রতা (ডেমো)",
      "অধ্যায়: কৃতজ্ঞতা ও সবর (ডেমো)",
    ];
    const statuses: HadithRecord["verification_status"][] = [
      "LOCKED",
      "VERIFIED",
      "RAW",
    ];
    const book = bookPool[index % bookPool.length];
    const status = statuses[index % statuses.length];
    return {
      schema_version: "1.0.0",
      id: `demo-hadith-${String(num).padStart(3, "0")}`,
      book_slug: book.slug,
      book_name_bn: book.name_bn,
      book_name_en: book.name_en,
      edition: "DEMO PREVIEW — Import real PDF to replace",
      chapter_bn: chapters[index % chapters.length],
      hadith_number: `DEMO-${String(100 + num)}`,
      narrator_bn: `[ডেমো রাবী স্লট #${num}] — আসল PDF থেকে ইম্পোর্ট করুন`,
      grade: book.grade,
      grade_source: book.grade_source,
      arabic_text: "النَّصُّ التَّجْرِيبِيُّ — أَضِفْ مَلَفَّ PDF حَقِيقِيًّا لِاسْتِبْدَالِ هَذَا الْمَثَالِ",
      bangla_translation: `[DEMO PREVIEW #${num}] এটি কেবল ইউআই লেআউট ও ভার্চুয়ালাইজড ভল্ট যাচাইয়ের জন্য একটি নমুনা স্লট। প্রকাশের পূর্বে অবশ্যই আপনার যাচাইকৃত PDF গ্রন্থ ইম্পোর্ট করুন।`,
      source_pdf_file: `${book.slug}.pdf`,
      source_pdf_page: 12 + index * 3,
      sha256_hash: `demo${num.toString(16).padStart(4, "0")}a91f8c2d7e6b543210fedcba9876543210`,
      simhash_hex: `7a3f${num.toString(16).padStart(4, "0")}`,
      hijri_tags: index % 3 === 0 ? ["Jummah"] : index % 2 === 0 ? ["Ramadan"] : ["Daily"],
      topic_tags: ["DEMO", "UI-PREVIEW"],
      verification_status: status,
      duplicate_of_id: num === 14 ? "demo-hadith-002" : null,
      similarity_score: num === 14 ? 0.91 : 0.14 + (index % 5) * 0.06,
      approved_by: status === "LOCKED" ? "demo-preview-reviewer" : null,
      approved_at: status === "LOCKED" ? "2026-01-20T09:15:00Z" : null,
      created_at: "2026-01-10T08:00:00Z",
      updated_at: "2026-01-20T09:15:00Z",
      is_demo: true,
    };
  }
);

export const INITIAL_PLANNER_QUEUE: PlannerQueueItem[] = [
  {
    id: "plan-01",
    hadith_id: "demo-hadith-001",
    hadith_number: "DEMO-101",
    book_name_bn: "ডেমো গ্রন্থ — বুখারী স্লট",
    grade: "সহীহ",
    grade_source: "ইমাম বুখারী (DEMO)",
    hijri_slot: "Jumada al-Thani 1448 · Friday",
    occasion_tag: "Jummah",
    topic_bn: "নিয়্যতের বিশুদ্ধতা ও নীরব ইখলাস (ডেমো)",
    suggested_mood: "fajr_blue_gold",
    similarity_check: {
      sha256_match: false,
      simhash_distance: 28,
      bge_m3_cosine: 0.21,
    },
    scheduled_date: "2026-12-30",
    status: "READY",
  },
  {
    id: "plan-02",
    hadith_id: "demo-hadith-014",
    hadith_number: "DEMO-114",
    book_name_bn: "ডেমো গ্রন্থ — রিয়াদুস সালেহীন স্লট",
    grade: "মুত্তাফাকুন আলাইহি",
    grade_source: "বুখারী ও মুসলিম (DEMO)",
    hijri_slot: "Jumada al-Thani 1448 · Saturday",
    occasion_tag: "Daily Reminder",
    topic_bn: "সময়ের মূল্য ও ক্ষণস্থায়ী জীবন (ডেমো)",
    suggested_mood: "maghrib_amber",
    similarity_check: {
      sha256_match: false,
      simhash_distance: 4,
      bge_m3_cosine: 0.91,
      warning: "High bge-m3 semantic similarity (0.91) with DEMO-102. Review angle before scripting.",
    },
    scheduled_date: "2026-12-31",
    status: "WARNING",
  },
  {
    id: "plan-03",
    hadith_id: "demo-hadith-006",
    hadith_number: "DEMO-106",
    book_name_bn: "ডেমো গ্রন্থ — মিশকাত স্লট",
    grade: "হাসান",
    grade_source: "শাইখ আল-আলবানী (DEMO)",
    hijri_slot: "Upcoming Ramadan Prep",
    occasion_tag: "Ramadan",
    topic_bn: "ধৈর্য ও প্রশান্ত হৃদয় (ডেমো)",
    suggested_mood: "night_emerald",
    similarity_check: {
      sha256_match: false,
      simhash_distance: 21,
      bge_m3_cosine: 0.38,
    },
    scheduled_date: "2027-01-01",
    status: "QUEUED",
  },
];

export const TEN_SYMBOLIC_SCENES: SceneCatalogItem[] = [
  {
    id: "rehal_book_classic",
    preset_id: "rehal_book",
    title_en: "1. RehalBook (Warm Study)",
    title_bn: "রেহালে উন্মুক্ত গ্রন্থ",
    symbolic_note: "Open wooden Rehal with glowing amber pages and seeded dust motes.",
    default_mood: "fajr_blue_gold",
    default_camera: "slow_push_in",
    default_seed: 42,
    estimated_triangles: 28_000,
    ethics_checked: true,
  },
  {
    id: "mashrabiya_arch_shafts",
    preset_id: "mashrabiya_arch",
    title_en: "2. Mashrabiya Arch (Light Shafts)",
    title_bn: "মাশরাবিয়া খিলান ও আলোকরশ্মি",
    symbolic_note: "Limestone Islamic arch casting geometric shadows with volumetric rays.",
    default_mood: "maghrib_amber",
    default_camera: "arch_reveal_glide",
    default_seed: 108,
    estimated_triangles: 52_000,
    ethics_checked: true,
  },
  {
    id: "hourglass_fleeting",
    preset_id: "hourglass",
    title_en: "3. Brass Hourglass (Fleeting Time)",
    title_bn: "সোনালী বালুঘড়ি",
    symbolic_note: "Brushed brass hourglass reminding viewers of finite time.",
    default_mood: "maghrib_amber",
    default_camera: "macro_drift_right",
    default_seed: 77,
    estimated_triangles: 32_000,
    ethics_checked: true,
  },
  {
    id: "dawn_sky_mercy",
    preset_id: "dawn_sky",
    title_en: "4. Dawn Sky (New Beginning)",
    title_bn: "ভোরের প্রশান্ত আকাশ",
    symbolic_note: "Calm horizon lifting from indigo to honey-gold mercy.",
    default_mood: "fajr_blue_gold",
    default_camera: "zenith_crane_down",
    default_seed: 314,
    estimated_triangles: 14_000,
    ethics_checked: true,
  },
  {
    id: "scale_of_deeds_balance",
    preset_id: "scale_of_deeds",
    title_en: "5. Scale of Deeds (Justice)",
    title_bn: "আমলের পাল্লা",
    symbolic_note: "Antique brass balance symbolizing sincerity and accountability.",
    default_mood: "night_emerald",
    default_camera: "orbital_hero_arc",
    default_seed: 512,
    estimated_triangles: 44_000,
    ethics_checked: true,
  },
  {
    id: "oasis_tranquil",
    preset_id: "oasis",
    title_en: "6. Tranquil Oasis (Gratitude)",
    title_bn: "শান্ত মরূদ্যান",
    symbolic_note: "Still reflective water evoking calm heart and Sadaqah Jariyah.",
    default_mood: "night_emerald",
    default_camera: "static_breathing",
    default_seed: 901,
    estimated_triangles: 36_000,
    ethics_checked: true,
  },
  {
    id: "rehal_book_fajr",
    preset_id: "rehal_book",
    title_en: "7. Sanctuary Rehal (Fajr Glow)",
    title_bn: "ফজরের আলোয় রেহাল",
    symbolic_note: "High-angle dawn push-in toward quiet calligraphy silhouette.",
    default_mood: "fajr_blue_gold",
    default_camera: "zenith_crane_down",
    default_seed: 204,
    estimated_triangles: 30_000,
    ethics_checked: true,
  },
  {
    id: "mashrabiya_courtyard",
    preset_id: "mashrabiya_arch",
    title_en: "8. Quiet Courtyard Arch",
    title_bn: "নীরব প্রাঙ্গণ খিলান",
    symbolic_note: "Evening courtyard archway with soft suspended lantern warmth.",
    default_mood: "night_emerald",
    default_camera: "slow_push_in",
    default_seed: 619,
    estimated_triangles: 49_000,
    ethics_checked: true,
  },
  {
    id: "hourglass_dramatic",
    preset_id: "hourglass",
    title_en: "9. Dramatic Pause Hourglass",
    title_bn: "নীরব বিরতির বালুঘড়ি",
    symbolic_note: "Minimalist backlit silhouette built for the 0.4s dramatic silence beat.",
    default_mood: "night_emerald",
    default_camera: "static_breathing",
    default_seed: 404,
    estimated_triangles: 26_000,
    ethics_checked: true,
  },
  {
    id: "dawn_horizon_closing",
    preset_id: "dawn_sky",
    title_en: "10. Horizon Closing & Badge",
    title_bn: "সমাপনী দিগন্ত ও রেফারেন্স",
    symbolic_note: "Wide serene closing horizon framed cleanly for the locked badge.",
    default_mood: "maghrib_amber",
    default_camera: "arch_reveal_glide",
    default_seed: 888,
    estimated_triangles: 16_000,
    ethics_checked: true,
  },
];

export const INITIAL_VOICE_PRESETS: Array<VoiceProfile & { preset_key: "alim_deep" | "gentle_nasihat" | "dramatic_reminder" }> = [
  {
    preset_key: "alim_deep",
    schema_version: "1.0.0",
    profile_id: "voice-alim-deep",
    display_name: "Alim Deep (Primary)",
    provider: "gemini_tts",
    model_id: "gemini-3.8-flash-tts",
    voice_id: "bn-BD-alim-warm-baritone",
    language_code: "bn-BD",
    style_prompt: "Calm, dignified Bangladeshi male Islamic scholar reading slowly with reverent warmth.",
    voice_seed: 42,
    chunk_pause_ms: 280,
    paragraph_pause_ms: 650,
    pre_lesson_silence_ms: 400,
    lexicon_version: "1.0.0",
    target_lufs: -14,
    true_peak_dbtp: -1,
    ambience_track_id: "halal-wind-soft-01",
    ambience_gain_db: -24,
    ambience_crossfade_sec: 2.5,
    consent_verified: true,
  },
  {
    preset_key: "gentle_nasihat",
    schema_version: "1.0.0",
    profile_id: "voice-gentle-nasihat",
    display_name: "Gentle Nasihat",
    provider: "elevenlabs_v3",
    model_id: "eleven_v3",
    voice_id: "bn-gentle-male-v3",
    language_code: "bn-BD",
    style_prompt: "Soft, compassionate reminder tone for Fajr and Ramadan reflections.",
    voice_seed: 108,
    chunk_pause_ms: 340,
    paragraph_pause_ms: 780,
    pre_lesson_silence_ms: 450,
    lexicon_version: "1.0.0",
    target_lufs: -14,
    true_peak_dbtp: -1,
    ambience_track_id: "halal-dawn-air-02",
    ambience_gain_db: -26,
    ambience_crossfade_sec: 3.0,
    consent_verified: true,
  },
  {
    preset_key: "dramatic_reminder",
    schema_version: "1.0.0",
    profile_id: "voice-dramatic-reminder",
    display_name: "Dramatic Reminder",
    provider: "edge_tts",
    model_id: "edge-tts",
    voice_id: "bn-BD-PradeepNeural",
    language_code: "bn-BD",
    style_prompt: "Focused measured cadence with crisp pauses before the core Hadith lesson.",
    voice_seed: 77,
    chunk_pause_ms: 240,
    paragraph_pause_ms: 600,
    pre_lesson_silence_ms: 400,
    lexicon_version: "1.0.0",
    target_lufs: -14,
    true_peak_dbtp: -1,
    ambience_track_id: "halal-desert-breeze-03",
    ambience_gain_db: -24,
    ambience_crossfade_sec: 2.0,
    consent_verified: true,
  },
];

export const INITIAL_SUBTITLES: SubtitleCue[] = [
  {
    id: "cue-1",
    start_ms: 0,
    end_ms: 4200,
    text_bn: "আমাদের প্রতিটি কাজের আসল মূল্য নির্ভর করে অন্তরের নিয়্যতের ওপর।",
    beat_role: "hook",
  },
  {
    id: "cue-2",
    start_ms: 4200,
    end_ms: 9100,
    text_bn: "[ডেমো স্লট] রাসূলুল্লাহ ﷺ-এর বাণীর আসল বাংলা অনুবাদ এখানে SQLite ভল্ট থেকে যুক্ত হবে।",
    beat_role: "hadith_quote",
  },
  {
    id: "cue-3",
    start_ms: 9100,
    end_ms: 13500,
    text_bn: "মানুষের প্রশংসার চেয়ে আল্লাহর সন্তুষ্টিই মুমিনের প্রকৃত পাথেয়।",
    beat_role: "example",
  },
  {
    id: "cue-4",
    start_ms: 13900,
    end_ms: 18400,
    text_bn: "(+400ms নীরব বিরতির পর) আজই নিজের নিয়্যত নতুন করে পরিশুদ্ধ করুন।",
    beat_role: "core_lesson",
    shifted_pause_ms: 400,
  },
  {
    id: "cue-5",
    start_ms: 18400,
    end_ms: 22000,
    text_bn: "ভিডিওটি শেয়ার করে কল্যাণের বার্তা ছড়িয়ে দিন।",
    beat_role: "closing",
  },
];

export const INITIAL_JOBS: PipelineJob[] = [
  {
    schema_version: "1.0.0",
    job_id: "job-demo-render-01",
    hadith_id: "demo-hadith-001",
    stage: "render",
    status: "RUNNING",
    stage_hash: "8f3c2d9a1e4b7065",
    upstream_hashes: { ocr: "a12b3c", script: "d45e6f", voice: "789abc", align: "def012" },
    resumable_checkpoint: "frame_324_of_660",
    eta_seconds: 42,
    peak_ram_mb: 3840,
    created_at: "2026-12-30T10:40:00Z",
    updated_at: "2026-12-30T10:42:15Z",
  },
  {
    schema_version: "1.0.0",
    job_id: "job-demo-qa-02",
    hadith_id: "demo-hadith-002",
    stage: "qa",
    status: "COMPLETED",
    stage_hash: "4a9e1c7b2d5f8011",
    upstream_hashes: { ocr: "a12b3c", script: "91ab00", voice: "bc4421", render: "510fe2" },
    artifact_path: "vault/approvals/demo-002/qa_thumb.webp",
    artifact_sha256: "9b1d4f7a2c8e0312",
    resumable_checkpoint: "done",
    eta_seconds: 0,
    peak_ram_mb: 2910,
    created_at: "2026-12-30T09:10:00Z",
    updated_at: "2026-12-30T09:16:40Z",
  },
  {
    schema_version: "1.0.0",
    job_id: "job-demo-voice-03",
    hadith_id: "demo-hadith-006",
    stage: "voice",
    status: "SKIPPED_CACHE_HIT",
    stage_hash: "c7d1e8f2a4b60932",
    upstream_hashes: { ocr: "f32a11", script: "78de20" },
    artifact_path: "cache/audio/demo-006_mastered.wav",
    resumable_checkpoint: "cache_verified",
    eta_seconds: 0,
    peak_ram_mb: 620,
    created_at: "2026-12-30T08:50:00Z",
    updated_at: "2026-12-30T08:50:02Z",
  },
];

export const INITIAL_MODELS: LocalModelEntry[] = [
  {
    id: "qwen3.5:4b",
    display_name: "Qwen3.5-4B (Local Ollama)",
    purpose: "Routine Bangla rewrites, SEO tags, timeline JSON (keep_alive=0s verified)",
    disk_estimate_gb: 4.0,
    size_bytes: 4_294_967_296,
    license: "Apache-2.0",
    commercial_ok: true,
    sha256: "7f3251fa6878 (Ollama verified digest)",
    download_url: "ollama://qwen3.5:4b",
    runtime: "ollama",
    installed: true,
    path_hint: "Ollama local store",
  },
  {
    id: "bge-m3",
    display_name: "BGE-M3 Embedding (1024-dim)",
    purpose: "Bangla + Arabic semantic dedupe stored in SQLite (keep_alive=0s verified)",
    disk_estimate_gb: 1.2,
    size_bytes: 1_288_490_188,
    license: "MIT",
    commercial_ok: true,
    sha256: "790764642607 (Ollama verified digest)",
    download_url: "ollama://bge-m3",
    runtime: "ollama",
    installed: true,
    path_hint: "Ollama local store",
  },
  {
    id: "mozilla-ai/whisper-large-v3-turbo-bn",
    display_name: "Whisper Large-v3-Turbo-BN",
    purpose: "Bangladeshi Bangla word-level alignment & +400ms pause-safe .srt sync",
    disk_estimate_gb: 3.0,
    size_bytes: 3_237_478_400,
    license: "Apache-2.0",
    commercial_ok: true,
    sha256: "33ab68031dcf992096c188a506d3599439cc2f297a9b4a0c634ea22a33009a31",
    download_url: "https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn",
    runtime: "mlx",
    installed: true,
    path_hint: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl/library/models/whisper-bn",
  },
  {
    id: "EMTIAZZ/banglabox-bangladeshi-bangla-tts",
    display_name: "BanglaBox TTS (Optional Consent-Only)",
    purpose: "Optional MIT zero-shot local cloning — NEVER clone any speaker without explicit consent",
    disk_estimate_gb: 2.1,
    size_bytes: 2_254_857_830,
    license: "MIT model (gated corpus)",
    commercial_ok: true,
    sha256: "pending-manifest-pin",
    download_url: "https://huggingface.co/EMTIAZZ/banglabox-bangladeshi-bangla-tts",
    runtime: "optional-plugin",
    installed: false,
    path_hint: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl/library/models/banglabox",
  },
];

export const DEFAULT_SCRIPT_DRAFT = `[হুক — ০–৪ সেকেন্ড]
আমাদের প্রতিটি কাজের আসল মূল্য লুকিয়ে আছে আমাদের অন্তরের নিয়্যতে।

[হাদিস পাঠ — ৪–৯ সেকেন্ড · ডেমো স্লট]
(এখানে নির্বাচিত যাচাইকৃত PDF হাদিসের অবিকৃত আরবি ও বাংলা অনুবাদ SQLite থেকে সরাসরি বসবে।)

[নীরব বিরতি — +৪০০ms]

[মূল শিক্ষা — ৯–১৯ সেকেন্ড]
মানুষ দেখুক বা না দেখুক, প্রশংসা করুক বা না করুক — খাঁটি নিয়্যতই একটি সাধারণ কাজকে ইবাদতে পরিণত করে। আজই নিজেকে জিজ্ঞেস করুন: আমি কেন এই কাজটি করছি?

[সমাপনী — ১৯–২২ সেকেন্ড]
উপকার পেলে শেয়ার করে কল্যাণের বার্তা ছড়িয়ে দিন।`;
