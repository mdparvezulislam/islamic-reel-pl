import { create } from "zustand";
import type {
  FilmTimeline,
  HadithRecord,
  VoiceProfile,
} from "@islamic-reel-pl/shared-types";
import {
  DEFAULT_PRONUNCIATION_LEXICON,
  type LexiconEntry,
} from "@islamic-reel-pl/audio-dictionary";
import {
  DEFAULT_SCRIPT_DRAFT,
  INITIAL_BOOKS,
  INITIAL_DEMO_HADITHS,
  INITIAL_VOICE_PRESETS,
  TEN_SYMBOLIC_SCENES,
  type BookLibraryEntry,
} from "../data/demoData";
import type { StudioRoute } from "../i18n/translations";
import { apiUrl, resolveApiOrigin, apiFetch } from "../lib/apiBase";
import {
  fetchSystemMetrics,
  invokeBackupDatabase,
  invokeCleanCache,
  invokeSaveSetting,
} from "../lib/tauriBridge";

export type { StudioRoute };
export type UiLocale = "en" | "bn";
export type StudioTheme = "light" | "dark";
export type NoticeTone = "info" | "success" | "error";

export interface StudioSettings {
  locale: UiLocale;
  dataDir: string;
  cacheDir: string;
  externalSsdPath: string;
  ollamaBaseUrl: string;
  ollamaModel: string;
  embeddingModel: "bge-m3" | "multilingual-e5-small";
  publisherMode: "webhook" | "cli" | "manual";
  publisherWebhookUrl: string;
  publisherCliCmd: string;
  telegramChatId: string;
  launchdEnabled: boolean;
  launchdTime: string;
  launchdDailyCount: number;
  defaultVoiceTier: "gemini_tts" | "elevenlabs_v3" | "edge_tts" | "banglabox_lora";
}

interface CommandSnapshot {
  kind: "script";
  scriptDraft: string;
  label: string;
}

const HISTORY_LIMIT = 50;

function readInitialTheme(): StudioTheme {
  if (typeof window === "undefined") return "light";
  try {
    const saved = window.localStorage.getItem("hms_theme");
    return saved === "dark" || saved === "light" ? saved : "light";
  } catch {
    return "light";
  }
}

function readInitialLocale(): UiLocale {
  if (typeof window === "undefined") return "en";
  try {
    const saved = window.localStorage.getItem("hms_locale");
    return saved === "bn" || saved === "en" ? saved : "en";
  } catch {
    return "en";
  }
}

function applyThemeToDom(theme: StudioTheme) {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = theme;
  document.documentElement.classList.toggle("dark", theme === "dark");
  try {
    window.localStorage.setItem("hms_theme", theme);
  } catch {
    // ignore storage errors
  }
}

function applyLocaleToDom(locale: UiLocale) {
  if (typeof document === "undefined") return;
  document.documentElement.lang = locale;
  try {
    window.localStorage.setItem("hms_locale", locale);
  } catch {
    // ignore storage errors
  }
}

export interface PublishCopyMeta {
  title: string;
  hook?: string;
  description: string;
  first_comment: string;
  hashtags?: string;
  emoji_free?: boolean;
  source?: string;
}

export interface VaultExportItem {
  job_id: string;
  hadith_id?: string | null;
  duration_sec?: number | null;
  beat_count?: number;
  mp4_url: string;
  audio_url?: string | null;
  srt_url?: string | null;
  poster_url?: string | null;
  mp4_bytes: number;
  qa_thumb_url: string | null;
  rel_path?: string;
  publish_copy?: PublishCopyMeta | null;
  updated_at: string;
}

export interface BackupItem {
  name: string;
  size_kb: number;
  created_at: string;
  path: string;
}

export interface ScenePlateItem {
  asset_id?: string;
  file: string;
  title_en?: string;
  title_bn?: string;
  mood?: string;
  fx_preset?: string;
  use_count?: number;
  ethics_verified?: boolean;
  url: string;
  size_kb: number;
}

export interface PipelineJobRow {
  job_id: string;
  hadith_id: string;
  stage: string;
  status: string;
  stage_hash: string;
  artifact_path?: string | null;
  resumable_checkpoint: string;
  updated_at: string;
}

export interface PublishAttemptRow {
  idempotency_key: string;
  job_id: string;
  platform: string;
  status: string;
  attempt_count: number;
  last_error_redacted?: string | null;
  updated_at: string;
}

export interface ApprovalRow {
  approval_id: string;
  job_id: string;
  hadith_id: string;
  channel: string;
  decision: string;
  approver_id: string;
  script_snapshot_sha256: string;
  decided_at: string;
}

export interface QaReportRow {
  report_id: string;
  job_id: string;
  passed: boolean;
  report: Record<string, unknown>;
  created_at: string;
}

export interface RenderProgressStep {
  pct: number;
  stage: string;
  detail: string;
  status: "active" | "ok" | "warn" | "error";
  elapsed_sec: number;
}

export interface BgPublishState {
  active: boolean;
  job_id: string;
  platform: string;
  mode: "draft" | "live";
  pct: number;
  stage: string;
  detail: string;
  elapsed_sec: number;
  ok?: boolean;
  results: Array<{ platform: string; status: string; url?: string; error?: string }>;
}

export interface RenderProgress {
  active: boolean;
  pct: number;
  stage: string;
  detail: string;
  elapsed_sec: number;
  voice_model?: string;
  scenes_selected?: string[];
  live_svgs_selected?: string[];
  error_detail?: string;
  steps?: RenderProgressStep[];
}

export interface LiveEnvStatus {
  gemini_configured: boolean;
  elevenlabs_configured?: boolean;
  facebook_token_set: boolean;
  facebook_page_id_set: boolean;
  youtube_secrets_ready: boolean;
  youtube_refresh_set: boolean;
  telegram_set?: boolean;
  publish_mode: string;
  ollama_model: string;
}

export interface LiveModelRow {
  id: string;
  display_name: string;
  purpose: string;
  runtime: string;
  license: string;
  commercial_ok: boolean;
  installed: boolean;
  loaded_in_ram?: boolean;
  size_bytes: number;
  sha256: string;
  path_hint: string;
}

export interface BookIndexProgress {
  pdf_file: string;
  total_pages: number;
  last_completed_page: number;
  status: "IDLE" | "RUNNING" | "PAUSED" | "COMPLETED" | "ERROR";
  hadiths_found: number;
  pages_skipped: number;
  errors_count: number;
  last_message?: string | null;
  pct: number;
  updated_at: string;
}

export interface CleanupPreview {
  broken_exports: Array<{ job_id: string; bytes: number; reason: string }>;
  orphan_approvals: Array<{ job_id: string; bytes: number; reason: string }>;
  reclaimable_bytes: number;
  count: number;
}

export interface RealHadithRow extends HadithRecord {
  is_demo?: boolean;
  printed_page?: string | null;
  bbox_json?: string | null;
  spoken_script_bn?: string | null;
}

export interface TimelineBeat {
  id: string;
  index: number;
  scene: string;
  mood: string;
  icon: string;
  start_sec: number;
  end_speech_sec?: number;
  end_sec: number;
  narration_bn: string;
  caption_bn: string;
  arabic?: string;
  pill?: string;
  word_timings?: Array<{ word: string; start_ms: number; end_ms: number }>;
}

interface StudioState {
  activeRoute: StudioRoute;
  mobileNavOpen: boolean;
  theme: StudioTheme;
  metrics: {
    ram_used_mb: number;
    ram_total_mb: number;
    ram_pressure_pct: number;
    cache_size_bytes: number;
    cache_cap_bytes: number;
    vault_size_bytes: number;
    library_size_bytes: number;
    exports_size_bytes: number;
    approval_proofs_bytes: number;
    active_heavy_job: string | null;
    ollama_loaded: boolean;
    ollama_loaded_models?: string[];
    time_machine_excluded?: boolean;
  };
  books: BookLibraryEntry[];
  hadiths: RealHadithRow[];
  selectedHadithId: string;
  scriptDraft: string;
  scriptApproved: boolean;
  scriptApprovedAt: string | null;
  autosaveStatus: "saved" | "saving";
  voiceProfile: VoiceProfile;
  savedVoiceProfiles: VoiceProfile[];
  lexicon: LexiconEntry[];
  activeSceneId: string;
  visualMood: FilmTimeline["visual_dna_mood"];
  sceneSeed: number;
  cameraPreset: FilmTimeline["scenes"][number]["camera_preset"];
  isPlaying: boolean;
  playheadSec: number;
  durationSec: number;
  scenePlates: ScenePlateItem[];
  vaultExports: VaultExportItem[];
  indexProgress: BookIndexProgress[];
  cleanupPreview: CleanupPreview | null;
  backups: BackupItem[];
  pipelineJobs: PipelineJobRow[];
  publishAttempts: PublishAttemptRow[];
  approvals: ApprovalRow[];
  qaReports: QaReportRow[];
  embeddingsCount: number;
  envStatus: LiveEnvStatus | null;
  settings: StudioSettings;
  lastActionNotice: string | null;
  noticeTone: NoticeTone;
  undoStack: CommandSnapshot[];
  redoStack: CommandSnapshot[];
  isLiveVault: boolean;
  isHydrating: boolean;
  isBusyAction: boolean;
  renderProgress: RenderProgress | null;
  bgPublish: BgPublishState | null;
  latestRenderedJobId: string | null;
  clearLatestRenderedJob: () => void;
  dataDirDisplay: string;
  cacheDirDisplay: string;

  hydrateFromVault: (silent?: boolean) => Promise<void>;
  extractNextPages: (fileName?: string, startPage?: number, count?: number) => Promise<void>;
  importPdfFile: (file: File, meta: { titleEn: string; titleBn: string; edition: string; mode: string }) => Promise<boolean>;
  updateHadithRecord: (id: string, patch: Partial<RealHadithRow>) => Promise<boolean>;
  deleteHadithRecord: (id: string) => Promise<boolean>;
  approveHadithLive: (id: string) => Promise<void>;
  generateScriptDraft: (id: string, engine?: "auto" | "ollama" | "gemini") => Promise<void>;
  approveScriptLive: (id: string, script: string) => Promise<void>;
  startBackgroundPublish: (payload: {
    jobId: string;
    platform: "facebook" | "youtube" | "both" | "kit";
    mode: "draft" | "live";
    title: string;
    description: string;
    comment: string;
  }) => Promise<void>;
  dismissBgPublish: () => void;
  runOneClickReel: (id: string, forceVoice?: boolean) => Promise<void>;
  saveVoiceProfileLive: (profile: VoiceProfile) => Promise<void>;
  createPublishDraft: (jobId: string, platform: "both" | "youtube" | "facebook") => Promise<void>;
  deleteExportLive: (jobId: string) => Promise<void>;
  cleanupBrokenExports: () => Promise<void>;
  startBookIndexer: (pdfFile: string, startPage?: number, maxPages?: number) => Promise<void>;
  pauseBookIndexer: (pdfFile: string) => Promise<void>;
  openVaultPath: (relPath: string) => Promise<void>;
  setActiveRoute: (route: StudioRoute) => void;
  setMobileNavOpen: (open: boolean) => void;
  setTheme: (theme: StudioTheme) => void;
  toggleTheme: () => void;
  setLocale: (locale: UiLocale) => void;
  toggleLocale: () => void;
  setNotice: (message: string | null, tone?: NoticeTone) => void;
  setSelectedHadithId: (id: string) => void;
  updateScriptDraft: (text: string, label?: string) => void;
  setAutosaveStatus: (status: "saved" | "saving") => void;
  undo: () => void;
  redo: () => void;
  forceSaveNotice: () => void;
  selectVoicePreset: (profileId: string) => void;
  updateVoiceProfile: (patch: Partial<VoiceProfile>) => void;
  addLexiconEntry: (entry: LexiconEntry) => Promise<void>;
  updateLexiconEntryLocal: (index: number, entry: LexiconEntry) => void;
  commitLexiconEntry: (entry: LexiconEntry) => Promise<void>;
  deleteLexiconEntry: (index: number) => Promise<void>;
  setActiveSceneId: (id: string) => void;
  setVisualMood: (mood: FilmTimeline["visual_dna_mood"]) => void;
  setSceneSeed: (seed: number) => void;
  setCameraPreset: (preset: FilmTimeline["scenes"][number]["camera_preset"]) => void;
  setIsPlaying: (playing: boolean) => void;
  togglePlaying: () => void;
  setPlayheadSec: (sec: number) => void;
  cleanCacheNow: () => Promise<void>;
  freeAiRamNow: () => Promise<void>;
  triggerSqliteBackup: () => Promise<void>;
  updateSettingsLocal: (patch: Partial<StudioSettings>) => void;
  saveSettingsToDb: (overrides?: Partial<StudioSettings>) => Promise<void>;
}

const initialLocale = readInitialLocale();
const initialTheme = readInitialTheme();

export const useStudioStore = create<StudioState>((set, get) => ({
  activeRoute: "dashboard",
  mobileNavOpen: false,
  theme: initialTheme,
  metrics: {
    ram_used_mb: 0,
    ram_total_mb: 8192,
    ram_pressure_pct: 0,
    cache_size_bytes: 0,
    cache_cap_bytes: 2 * 1024 * 1024 * 1024,
    vault_size_bytes: 0,
    library_size_bytes: 0,
    exports_size_bytes: 0,
    approval_proofs_bytes: 0,
    active_heavy_job: null,
    ollama_loaded: false,
    ollama_loaded_models: [],
    time_machine_excluded: false,
  },
  books: INITIAL_BOOKS,
  hadiths: INITIAL_DEMO_HADITHS,
  selectedHadithId: INITIAL_DEMO_HADITHS[0].id,
  scriptDraft: DEFAULT_SCRIPT_DRAFT,
  scriptApproved: false,
  scriptApprovedAt: null,
  autosaveStatus: "saved",
  voiceProfile: INITIAL_VOICE_PRESETS[0],
  savedVoiceProfiles: [],
  lexicon: [...DEFAULT_PRONUNCIATION_LEXICON],
  activeSceneId: TEN_SYMBOLIC_SCENES[0].id,
  visualMood: "fajr_blue_gold",
  sceneSeed: 42,
  cameraPreset: "slow_push_in",
  isPlaying: false,
  playheadSec: 0,
  durationSec: 22,
  scenePlates: [],
  vaultExports: [],
  indexProgress: [],
  cleanupPreview: null,
  backups: [],
  pipelineJobs: [],
  publishAttempts: [],
  approvals: [],
  qaReports: [],
  embeddingsCount: 0,
  envStatus: null,
  settings: {
    locale: initialLocale,
    dataDir: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl",
    cacheDir: "~/Library/Caches/com.projuktilabs.islamic-reel-pl",
    externalSsdPath: "/Volumes/StudioVault/islamic-reel-archive",
    ollamaBaseUrl: "http://127.0.0.1:11434",
    ollamaModel: "qwen3.5:4b",
    embeddingModel: "bge-m3",
    publisherMode: "webhook",
    publisherWebhookUrl: "http://127.0.0.1:4100/api/webhooks/hadith-bundle",
    publisherCliCmd: "hms publish --bundle ./outbox/latest",
    telegramChatId: "",
    launchdEnabled: false,
    launchdTime: "02:00",
    launchdDailyCount: 2,
    defaultVoiceTier: "gemini_tts",
  },
  lastActionNotice: null,
  noticeTone: "info",
  undoStack: [],
  redoStack: [],
  isLiveVault: false,
  isHydrating: true,
  isBusyAction: false,
  renderProgress: null,
  bgPublish: null,
  latestRenderedJobId: null,
  clearLatestRenderedJob: () => set({ latestRenderedJobId: null }),
  dataDirDisplay: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl",
  cacheDirDisplay: "~/Library/Caches/com.projuktilabs.islamic-reel-pl",

  hydrateFromVault: async (silent = false) => {
    if (!silent) set({ isHydrating: true });
    try {
      await resolveApiOrigin();
      const res = await apiFetch("/api/vault/summary", { cache: "no-store" });
      if (!res.ok) {
        set({ isHydrating: false });
        return;
      }
      const data = await res.json();
      const realBooks: BookLibraryEntry[] = (data.books || []).map((b: Record<string, unknown>) => ({
        id: String(b.id),
        slug: String(b.book_slug),
        title_bn: String(b.book_name_bn),
        title_en: String(b.book_name_en || b.book_name_bn),
        edition: String(b.edition),
        publisher: "Local Vault PDF",
        pages: Number(b.total_pages || 0),
        pdf_mode: (b.pdf_mode as BookLibraryEntry["pdf_mode"]) || "scanned",
        ocr_status: "READY",
        imported_at: String(b.created_at || "").slice(0, 10),
        file_name: String(b.pdf_file),
        is_demo: false as unknown as true,
      }));
      const realHadiths: RealHadithRow[] = (data.hadiths || []).map((h: HadithRecord) => ({
        ...h,
        is_demo: false,
      }));
      const realLexicon: LexiconEntry[] = (data.lexicon || []).map((l: Record<string, unknown>) => ({
        source: String(l.source),
        spoken_bn: String(l.spoken_bn),
        category: (l.category as LexiconEntry["category"]) || "custom",
        pause_after_ms: Number(l.pause_after_ms || 150),
      }));
      const saved = (data.saved_settings || {}) as Record<string, string>;
      const savedProfiles = (data.voice_profiles || []) as VoiceProfile[];

      set((state) => {
        const stillValidSelection = realHadiths.some((h) => h.id === state.selectedHadithId);
        const nextSelected =
          realHadiths.length > 0
            ? stillValidSelection
              ? state.selectedHadithId
              : realHadiths[0].id
            : state.selectedHadithId;
        const latestApproval = (data.approvals || []).find(
          (a: ApprovalRow) => a.hadith_id === nextSelected
        );
        return {
          isHydrating: false,
          isLiveVault: true,
          books: realBooks,
          hadiths: realHadiths,
          selectedHadithId: nextSelected,
          lexicon: realLexicon.length > 0 ? realLexicon : state.lexicon,
          savedVoiceProfiles: savedProfiles,
          voiceProfile: savedProfiles[0] ?? state.voiceProfile,
          metrics: data.metrics ? { ...state.metrics, ...data.metrics } : state.metrics,
          dataDirDisplay: String(data.data_dir || state.dataDirDisplay),
          cacheDirDisplay: String(data.cache_dir || state.cacheDirDisplay),
          settings: {
            ...state.settings,
            dataDir: String(data.data_dir || state.settings.dataDir),
            cacheDir: String(data.cache_dir || state.settings.cacheDir),
            ...(saved.externalSsdPath ? { externalSsdPath: saved.externalSsdPath } : {}),
            ...(saved.publisherWebhookUrl ? { publisherWebhookUrl: saved.publisherWebhookUrl } : {}),
            ...(saved.publisherCliCmd ? { publisherCliCmd: saved.publisherCliCmd } : {}),
            ...(saved.publisherMode ? { publisherMode: saved.publisherMode as StudioSettings["publisherMode"] } : {}),
            ...(saved.telegramChatId !== undefined ? { telegramChatId: saved.telegramChatId } : {}),
            ...(saved.launchdEnabled ? { launchdEnabled: saved.launchdEnabled === "true" } : {}),
            ...(saved.launchdTime ? { launchdTime: saved.launchdTime } : {}),
            ...(saved.launchdDailyCount ? { launchdDailyCount: Number(saved.launchdDailyCount) || 2 } : {}),
          },
          vaultExports: (data.exports || []).map((e: VaultExportItem) => ({
            ...e,
            mp4_url: apiUrl(e.mp4_url),
            audio_url: e.audio_url ? apiUrl(e.audio_url) : null,
            srt_url: e.srt_url ? apiUrl(e.srt_url) : null,
            poster_url: e.poster_url ? apiUrl(e.poster_url) : null,
            qa_thumb_url: e.qa_thumb_url ? apiUrl(e.qa_thumb_url) : null,
          })),
          backups: data.backups || [],
          indexProgress: data.index_progress || [],
          cleanupPreview: data.cleanup_preview || null,
          scenePlates: (data.scene_plates || []).map((p: ScenePlateItem) => ({
            ...p,
            url: apiUrl(p.url),
          })),
          pipelineJobs: data.pipeline_jobs || [],
          publishAttempts: data.publish_attempts || [],
          approvals: data.approvals || [],
          qaReports: data.qa_reports || [],
          embeddingsCount: Number(data.embeddings_count || 0),
          envStatus: data.env_status || null,
          scriptApproved: Boolean(latestApproval),
          scriptApprovedAt: latestApproval ? String(latestApproval.decided_at).slice(11, 16) : null,
        };
      });
    } catch {
      set({ isHydrating: false });
    }
  },

  extractNextPages: async (fileName = "168_riyadus_saleheen_1-4.pdf", startPage, count = 2) => {
    const state = get();
    const maxPage = state.hadiths.reduce(
      (acc, h) => (h.source_pdf_file === fileName ? Math.max(acc, h.source_pdf_page) : acc),
      45
    );
    const nextStart = startPage ?? maxPage + 1;
    set({
      isBusyAction: true,
      lastActionNotice: `Extracting ${count} page(s) from ${fileName} (p.${nextStart}) via Gemini Vision…`,
      noticeTone: "info",
    });
    try {
      const res = await apiFetch("/api/pipeline/extract-pages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file: fileName, startPage: nextStart, count }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Extraction failed");
      await get().hydrateFromVault(true);
      set({
        isBusyAction: false,
        lastActionNotice: `Extracted ${json.extracted_count} Hadith(s) from pages ${json.pages_scanned} into SQLite.`,
        noticeTone: "success",
      });
    } catch (err) {
      set({
        isBusyAction: false,
        lastActionNotice: `OCR failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  importPdfFile: async (file, meta) => {
    set({ isBusyAction: true, lastActionNotice: `Copying ${file.name} to Vault…`, noticeTone: "info" });
    try {
      const qs = new URLSearchParams({
        file: file.name,
        titleEn: meta.titleEn,
        titleBn: meta.titleBn,
        edition: meta.edition,
        mode: meta.mode,
      });
      const res = await apiFetch(`/api/books/import-pdf?${qs.toString()}`, {
        method: "POST",
        headers: { "Content-Type": "application/pdf" },
        body: file,
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "PDF import failed");
      await get().hydrateFromVault(true);
      set({
        isBusyAction: false,
        lastActionNotice: `Imported ${json.pdf_file} (${json.total_pages} pages) into Protected Vault.`,
        noticeTone: "success",
      });
      return true;
    } catch (err) {
      set({
        isBusyAction: false,
        lastActionNotice: `PDF import error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
      return false;
    }
  },

  updateHadithRecord: async (id, patch) => {
    try {
      const res = await apiFetch("/api/hadiths/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, ...patch }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Update failed");
      await get().hydrateFromVault(true);
      set({
        lastActionNotice: `Saved edits for ${id} to SQLite (${json.verification_status}).`,
        noticeTone: "success",
      });
      return true;
    } catch (err) {
      set({
        lastActionNotice: `Save failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
      return false;
    }
  },

  deleteHadithRecord: async (id) => {
    try {
      const res = await apiFetch("/api/hadiths/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Delete failed");
      await get().hydrateFromVault(true);
      set({ lastActionNotice: `Removed Hadith ${id} from SQLite.`, noticeTone: "info" });
      return true;
    } catch (err) {
      set({
        lastActionNotice: `Delete failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
      return false;
    }
  },

  approveHadithLive: async (id) => {
    try {
      const res = await apiFetch("/api/hadiths/approve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Approve failed");
      set((state) => ({
        hadiths: state.hadiths.map((h) =>
          h.id === id ? { ...h, verification_status: "LOCKED" } : h
        ),
        lastActionNotice: `Hadith ${id} locked in SQLite Vault.`,
        noticeTone: "success",
      }));
    } catch (err) {
      set({
        lastActionNotice: `Approve failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  generateScriptDraft: async (id, engine = "auto") => {
    set({
      isBusyAction: true,
      lastActionNotice: `Generating Bangla narration draft (${engine})…`,
      noticeTone: "info",
    });
    try {
      const res = await apiFetch("/api/script/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, engine }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Draft generation failed");
      set((state) => ({
        isBusyAction: false,
        undoStack: [
          ...state.undoStack.slice(-(HISTORY_LIMIT - 1)),
          { kind: "script", scriptDraft: state.scriptDraft, label: "AI Draft" },
        ],
        redoStack: [],
        scriptDraft: String(json.script || ""),
        scriptApproved: false,
        autosaveStatus: "saved",
        lastActionNotice: `Generated draft via ${json.engine} (zero hallucination rule enforced).`,
        noticeTone: "success",
      }));
    } catch (err) {
      set({
        isBusyAction: false,
        lastActionNotice: `Script generation failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  approveScriptLive: async (id, script) => {
    try {
      const res = await apiFetch("/api/script/approve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, script }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Approval save failed");
      await get().hydrateFromVault(true);
      set({
        scriptApproved: true,
        scriptApprovedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        lastActionNotice: `Approval saved to SQLite (${json.approval_id}). Hadith locked.`,
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Approval error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  dismissBgPublish: () => set({ bgPublish: null }),

  startBackgroundPublish: async ({ jobId, platform, mode, title, description, comment }) => {
    set({
      bgPublish: {
        active: true,
        job_id: jobId,
        platform,
        mode,
        pct: 78,
        stage: "Publishing",
        detail: `Uploading ${platform === "both" ? "FB + YT + TG" : platform.toUpperCase()} in parallel…`,
        elapsed_sec: 0,
        results: [],
      },
    });
    const t0 = Date.now();
    const poll = window.setInterval(async () => {
      try {
        const pr = await apiFetch("/api/automation/progress", { cache: "no-store" });
        if (pr.ok) {
          const pd = await pr.json();
          const cur = get().bgPublish;
          if (!cur || !cur.active) return;
          set({
            bgPublish: {
              ...cur,
              pct: Math.max(cur.pct, Number(pd.pct || cur.pct)),
              stage: String(pd.stage || cur.stage),
              detail: String(pd.detail || cur.detail),
              elapsed_sec: Number(((Date.now() - t0) / 1000).toFixed(1)),
            },
          });
        }
      } catch {
        // ignore transient poll glitch
      }
    }, 650);

    try {
      const res = await apiFetch("/api/publish/direct", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jobId, platform, mode, title, description, comment }),
      });
      const json = await res.json();
      const rows = Array.isArray(json.results)
        ? json.results
        : json.error
          ? [{ platform, status: "error", error: String(json.error) }]
          : [];
      const elapsed = Number(json.elapsed_sec ?? ((Date.now() - t0) / 1000).toFixed(1));
      const ok = Boolean(res.ok && json.ok);
      set({
        bgPublish: {
          active: false,
          job_id: jobId,
          platform,
          mode,
          pct: 100,
          stage: ok ? "Published" : "Publish Warning",
          detail: ok
            ? `${platform === "both" ? "FB + YT + TG" : platform.toUpperCase()} done in ${elapsed}s`
            : String(json.error || rows.find((r: { error?: string }) => r.error)?.error || "Check platform status"),
          elapsed_sec: elapsed,
          ok,
          results: rows,
        },
        lastActionNotice: ok
          ? `Published ${jobId} in background (${elapsed}s).`
          : `Publish warning for ${jobId}: ${String(json.error || "see status pill")}`,
        noticeTone: ok ? "success" : "error",
      });
      await get().hydrateFromVault(true);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      set({
        bgPublish: {
          active: false,
          job_id: jobId,
          platform,
          mode,
          pct: 0,
          stage: "Publish Failed",
          detail: msg,
          elapsed_sec: Number(((Date.now() - t0) / 1000).toFixed(1)),
          ok: false,
          results: [{ platform, status: "error", error: msg }],
        },
        lastActionNotice: `Publish failed: ${msg}`,
        noticeTone: "error",
      });
    } finally {
      window.clearInterval(poll);
    }
  },

  runOneClickReel: async (id, forceVoice = false) => {
    set({
      isBusyAction: true,
      renderProgress: {
        active: true,
        pct: 3,
        stage: "Starting",
        detail: `Preparing Hadith ${id}…`,
        elapsed_sec: 0,
      },
      lastActionNotice: null,
    });
    let shownRenderedPreview = false;
    const poll = window.setInterval(async () => {
      try {
        const pr = await apiFetch("/api/automation/progress", { cache: "no-store" });
        if (pr.ok) {
          const pd = await pr.json();
          const stName = String(pd.stage || "Working");
          set({
            renderProgress: {
              active: Boolean(pd.active),
              pct: Number(pd.pct || 0),
              stage: stName,
              detail: String(pd.detail || ""),
              elapsed_sec: Number(pd.elapsed_sec || 0),
              voice_model: String(pd.voice_model || ""),
              scenes_selected: Array.isArray(pd.scenes_selected) ? pd.scenes_selected : [],
              live_svgs_selected: Array.isArray(pd.live_svgs_selected) ? pd.live_svgs_selected : [],
              error_detail: String(pd.error_detail || ""),
              steps: Array.isArray(pd.steps) ? pd.steps : [],
            },
          });
          // Instant video display the SECOND rendering finishes — don't wait for FB/YT/TG upload!
          const jobIdLive = String(pd.job_id || "");
          if (
            !shownRenderedPreview &&
            jobIdLive &&
            (stName === "Complete" || stName.startsWith("Publishing"))
          ) {
            shownRenderedPreview = true;
            await get().hydrateFromVault(true);
            set({
              latestRenderedJobId: jobIdLive,
              activeRoute: "queue",
            });
          }
        }
      } catch {
        // ignore transient poll error
      }
    }, 700);

    try {
      const res = await apiFetch("/api/automation/one-click-reel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, forceVoice }),
      });
      const json = await res.json();
      if (res.status === 202 && json.job_id) {
        // Async job accepted: the progress poll above drives the UI until COMPLETED.
        return;
      }
      if (!res.ok) throw new Error(String(json.error || "Render failed"));
      await get().hydrateFromVault(true);
      set({
        isBusyAction: false,
        latestRenderedJobId: String(json.job_id || ""),
        renderProgress: {
          active: false,
          pct: 100,
          stage: "Complete",
          detail: `${json.mp4_mb} MB · ${json.duration_sec}s ready`,
          elapsed_sec: Number(json.elapsed_sec || 0),
        },
        activeRoute: "queue",
        lastActionNotice: `Rendered ${json.job_id} (${json.duration_sec}s, ${json.mp4_mb} MB) — ready to preview & publish!`,
        noticeTone: "success",
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      const prevProg = get().renderProgress;
      set({
        isBusyAction: false,
        renderProgress: {
          active: false,
          pct: prevProg?.pct ?? 0,
          stage: "Failed",
          detail: msg,
          elapsed_sec: prevProg?.elapsed_sec ?? 0,
          voice_model: prevProg?.voice_model ?? "",
          scenes_selected: prevProg?.scenes_selected ?? [],
          live_svgs_selected: prevProg?.live_svgs_selected ?? [],
          error_detail: msg,
          steps: prevProg?.steps ?? [],
        },
        lastActionNotice: `Render error: ${msg}`,
        noticeTone: "error",
      });
    } finally {
      if (!get().renderProgress?.active) window.clearInterval(poll);
    }
  },

  saveVoiceProfileLive: async (profile) => {
    try {
      const res = await apiFetch("/api/voice/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Failed to save voice profile");
      await get().hydrateFromVault(true);
      set({
        voiceProfile: profile,
        lastActionNotice: `Saved Voice Profile "${profile.display_name}" to SQLite.`,
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Voice save failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  createPublishDraft: async (jobId, platform) => {
    try {
      const res = await apiFetch("/api/publish/draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jobId, platform }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Bundle creation failed");
      await get().hydrateFromVault(true);
      set({
        lastActionNotice: String(json.message || "Draft publish bundle created."),
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Publish draft error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  deleteExportLive: async (jobId) => {
    try {
      const res = await apiFetch("/api/exports/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jobId }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Delete export failed");
      await get().hydrateFromVault(true);
      set({
        lastActionNotice: String(json.message || `Deleted export ${jobId} & cleaned storage.`),
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Delete export error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  cleanupBrokenExports: async () => {
    try {
      const res = await apiFetch("/api/exports/cleanup", { method: "POST" });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Cleanup failed");
      await get().hydrateFromVault(true);
      set({
        lastActionNotice: String(json.message || "Cleanup finished."),
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Cleanup error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  startBookIndexer: async (pdfFile, startPage, maxPages = 20) => {
    try {
      const res = await apiFetch("/api/indexer/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file: pdfFile, startPage: startPage ?? null, maxPages }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Failed to start indexer");
      await get().hydrateFromVault(true);
      set({
        lastActionNotice: String(json.message || `Serial indexing started for ${pdfFile}.`),
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Indexer error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  pauseBookIndexer: async (pdfFile) => {
    try {
      const res = await apiFetch("/api/indexer/pause", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file: pdfFile }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Pause failed");
      await get().hydrateFromVault(true);
      set({
        lastActionNotice: `Paused serial indexing for ${pdfFile}.`,
        noticeTone: "info",
      });
    } catch (err) {
      set({
        lastActionNotice: `Pause error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  openVaultPath: async (relPath) => {
    try {
      const res = await apiFetch("/api/system/open", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: relPath }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Could not reveal path");
      set({ lastActionNotice: `Revealed in Finder: ${relPath}`, noticeTone: "info" });
    } catch (err) {
      set({
        lastActionNotice: `Finder open failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  setActiveRoute: (route) => set({ activeRoute: route, mobileNavOpen: false }),
  setMobileNavOpen: (open) => set({ mobileNavOpen: open }),
  setTheme: (theme) => {
    applyThemeToDom(theme);
    set({ theme });
  },
  toggleTheme: () =>
    set((state) => {
      const next: StudioTheme = state.theme === "light" ? "dark" : "light";
      applyThemeToDom(next);
      return { theme: next };
    }),
  setLocale: (locale) => {
    applyLocaleToDom(locale);
    set((state) => ({ settings: { ...state.settings, locale } }));
  },
  toggleLocale: () =>
    set((state) => {
      const next: UiLocale = state.settings.locale === "en" ? "bn" : "en";
      applyLocaleToDom(next);
      return { settings: { ...state.settings, locale: next } };
    }),
  setNotice: (message, tone = "info") => set({ lastActionNotice: message, noticeTone: tone }),
  setSelectedHadithId: (id) => set({ selectedHadithId: id }),

  updateScriptDraft: (text, label = "Edit script") =>
    set((state) => ({
      undoStack: [
        ...state.undoStack.slice(-(HISTORY_LIMIT - 1)),
        { kind: "script", scriptDraft: state.scriptDraft, label },
      ],
      redoStack: [],
      scriptDraft: text,
      scriptApproved: false,
      autosaveStatus: "saving",
    })),
  setAutosaveStatus: (status) => set({ autosaveStatus: status }),

  undo: () =>
    set((state) => {
      if (state.undoStack.length === 0) return state;
      const entry = state.undoStack[state.undoStack.length - 1];
      return {
        scriptDraft: entry.scriptDraft,
        undoStack: state.undoStack.slice(0, -1),
        redoStack: [
          ...state.redoStack,
          { kind: "script" as const, scriptDraft: state.scriptDraft, label: entry.label },
        ].slice(-HISTORY_LIMIT),
        lastActionNotice: `Undo: ${entry.label}`,
        noticeTone: "info",
      };
    }),
  redo: () =>
    set((state) => {
      if (state.redoStack.length === 0) return state;
      const entry = state.redoStack[state.redoStack.length - 1];
      return {
        scriptDraft: entry.scriptDraft,
        redoStack: state.redoStack.slice(0, -1),
        undoStack: [
          ...state.undoStack,
          { kind: "script" as const, scriptDraft: state.scriptDraft, label: entry.label },
        ].slice(-HISTORY_LIMIT),
        lastActionNotice: `Redo: ${entry.label}`,
        noticeTone: "info",
      };
    }),
  forceSaveNotice: () => {
    set({
      autosaveStatus: "saved",
      lastActionNotice: "Snapshot synced locally.",
      noticeTone: "success",
    });
  },

  selectVoicePreset: (profileId) =>
    set(() => {
      const preset =
        INITIAL_VOICE_PRESETS.find((p) => p.profile_id === profileId) ??
        INITIAL_VOICE_PRESETS[0];
      return { voiceProfile: { ...preset } };
    }),
  updateVoiceProfile: (patch) =>
    set((state) => ({ voiceProfile: { ...state.voiceProfile, ...patch } })),

  addLexiconEntry: async (entry) => {
    set((state) => ({
      lexicon: [entry, ...state.lexicon.filter((i) => i.source !== entry.source)],
    }));
    try {
      const res = await apiFetch("/api/lexicon/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(entry),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      set({
        lastActionNotice: `Saved lexicon rule: ${entry.source} → ${entry.spoken_bn}`,
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Lexicon save failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },
  updateLexiconEntryLocal: (index, entry) =>
    set((state) => ({
      lexicon: state.lexicon.map((item, i) => (i === index ? entry : item)),
    })),
  commitLexiconEntry: async (entry) => {
    try {
      const res = await apiFetch("/api/lexicon/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(entry),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      set({
        lastActionNotice: `Updated rule: ${entry.source}`,
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Rule update failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },
  deleteLexiconEntry: async (index) => {
    const target = get().lexicon[index];
    set((state) => ({ lexicon: state.lexicon.filter((_, i) => i !== index) }));
    if (!target) return;
    try {
      const res = await apiFetch("/api/lexicon/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: target.source }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      set({ lastActionNotice: `Deleted rule: ${target.source}`, noticeTone: "info" });
    } catch (err) {
      set({
        lastActionNotice: `Delete failed: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },

  setActiveSceneId: (id) =>
    set(() => {
      const found = TEN_SYMBOLIC_SCENES.find((s) => s.id === id);
      if (!found) return { activeSceneId: id };
      return {
        activeSceneId: found.id,
        visualMood: found.default_mood,
        cameraPreset: found.default_camera,
        sceneSeed: found.default_seed,
      };
    }),
  setVisualMood: (mood) => set({ visualMood: mood }),
  setSceneSeed: (seed) => set({ sceneSeed: Math.max(0, Math.min(999999, Math.round(seed) || 0)) }),
  setCameraPreset: (preset) => set({ cameraPreset: preset }),
  setIsPlaying: (playing) => set({ isPlaying: playing }),
  togglePlaying: () => set((state) => ({ isPlaying: !state.isPlaying })),
  setPlayheadSec: (sec) =>
    set((state) => ({ playheadSec: Math.max(0, Math.min(state.durationSec, sec)) })),

  cleanCacheNow: async () => {
    try {
      const res = await apiFetch("/api/system/clean-cache", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        set((state) => ({
          metrics: data.metrics ? { ...state.metrics, ...data.metrics } : state.metrics,
          lastActionNotice: String(data.message || "Tier-2 cache cleaned."),
          noticeTone: "success",
        }));
        return;
      }
    } catch {
      // Tauri fallback
    }
    try {
      const res = await invokeCleanCache();
      const fresh = await fetchSystemMetrics();
      set((state) => ({
        metrics: fresh ? { ...state.metrics, ...fresh } : state.metrics,
        lastActionNotice: res.message,
        noticeTone: res.ok ? "success" : "info",
      }));
    } catch (err) {
      set({ lastActionNotice: `Cache clean failed: ${String(err)}`, noticeTone: "error" });
    }
  },

  freeAiRamNow: async () => {
    try {
      const res = await apiFetch("/api/system/free-ram", { method: "POST" });
      const data = await res.json();
      set((state) => ({
        metrics: data.metrics
          ? { ...state.metrics, ...data.metrics }
          : { ...state.metrics, ollama_loaded: false },
        lastActionNotice: String(data.message || "AI RAM released."),
        noticeTone: "success",
      }));
    } catch (err) {
      set({ lastActionNotice: `Free RAM failed: ${String(err)}`, noticeTone: "error" });
    }
  },

  triggerSqliteBackup: async () => {
    try {
      const res = await apiFetch("/api/system/backup-db", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        await get().hydrateFromVault(true);
        set({
          lastActionNotice: String(data.message || "SQLite backup verified."),
          noticeTone: data.ok ? "success" : "error",
        });
        return;
      }
    } catch {
      // Tauri fallback
    }
    try {
      const res = await invokeBackupDatabase();
      set({
        lastActionNotice: res.message,
        noticeTone: res.ok ? "success" : "error",
      });
    } catch (err) {
      set({ lastActionNotice: `Backup failed: ${String(err)}`, noticeTone: "error" });
    }
  },

  updateSettingsLocal: (patch) =>
    set((state) => {
      if (patch.locale) applyLocaleToDom(patch.locale);
      return { settings: { ...state.settings, ...patch } };
    }),

  saveSettingsToDb: async (overrides) => {
    const next = { ...get().settings, ...(overrides || {}) };
    if (overrides) {
      set({ settings: next });
      if (overrides.locale) applyLocaleToDom(overrides.locale);
    }
    const persistKeys: Array<keyof StudioSettings> = [
      "locale",
      "externalSsdPath",
      "ollamaBaseUrl",
      "ollamaModel",
      "embeddingModel",
      "publisherMode",
      "publisherWebhookUrl",
      "publisherCliCmd",
      "telegramChatId",
      "launchdEnabled",
      "launchdTime",
      "launchdDailyCount",
      "defaultVoiceTier",
    ];
    try {
      for (const k of persistKeys) {
        const val = String(next[k]);
        void invokeSaveSetting(k, val);
        const res = await apiFetch("/api/settings/save", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ key: k, value: val }),
        });
        if (!res.ok) throw new Error(`Failed saving ${k}`);
      }
      set({
        lastActionNotice: "Settings saved to SQLite app_settings.",
        noticeTone: "success",
      });
    } catch (err) {
      set({
        lastActionNotice: `Settings save error: ${err instanceof Error ? err.message : String(err)}`,
        noticeTone: "error",
      });
    }
  },
}));
